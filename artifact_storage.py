"""Private binary storage for uploaded files and completed research exports."""
from contextlib import contextmanager
from functools import lru_cache
import logging
import os
from urllib.parse import urlsplit
from uuid import uuid4

from sqlalchemy.exc import DBAPIError

UPLOAD_BUCKET = 'uploads'
REPORT_BUCKET = 'reports'
MIME = {'pdf': 'application/pdf',
        'docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'}
REPORT_REFERENCE = b'neon-object-v1:'
logger = logging.getLogger(__name__)


class ObjectStorageError(RuntimeError):
    """Safe error for API and worker status responses."""


def enabled():
    selected = os.getenv('RESEARCH_STORAGE_BACKEND', 'local').lower()
    if selected not in ('local', 'neon'):
        raise ObjectStorageError('RESEARCH_STORAGE_BACKEND must be local or neon.')
    return selected == 'neon'


@lru_cache(maxsize=1)
def client():
    import boto3
    from botocore.config import Config

    endpoint = os.getenv('AWS_ENDPOINT_URL_S3') or os.getenv('AWS_ENDPOINT_URL')
    key = os.getenv('AWS_ACCESS_KEY_ID')
    secret = os.getenv('AWS_SECRET_ACCESS_KEY')
    region = os.getenv('AWS_REGION') or os.getenv('AWS_DEFAULT_REGION')
    if not all((endpoint, key, secret, region)):
        raise ObjectStorageError('Configure the Neon object endpoint, region and access keys.')
    try:
        url = urlsplit(endpoint)
        allowed = url.scheme == 'https' or (
            url.scheme == 'http' and url.hostname in ('localhost', '127.0.0.1', '::1'))
        if not allowed or not url.hostname or url.username or url.password or url.query or url.fragment:
            raise ValueError()
    except ValueError:
        raise ObjectStorageError('Object storage requires a valid HTTPS endpoint.') from None
    return boto3.client(
        's3', endpoint_url=endpoint, region_name=region, aws_access_key_id=key,
        aws_secret_access_key=secret, aws_session_token=os.getenv('AWS_SESSION_TOKEN') or None,
        config=Config(signature_version='s3v4', s3={'addressing_style': 'path'},
                      connect_timeout=5, read_timeout=20, retries={'total_max_attempts': 2},
                      request_checksum_calculation='when_required', response_checksum_validation='when_required'),
    )


def request(operation, **kwargs):
    from botocore.exceptions import BotoCoreError, ClientError

    try:
        return getattr(client(), operation)(**kwargs)
    except (BotoCoreError, ClientError):
        raise ObjectStorageError('Private object storage request failed.') from None


def verify_buckets():
    for bucket in (UPLOAD_BUCKET, REPORT_BUCKET):
        request('list_objects_v2', Bucket=bucket, MaxKeys=1)


def read(bucket, key):
    from botocore.exceptions import BotoCoreError

    body = request('get_object', Bucket=bucket, Key=key)['Body']
    try:
        return body.read()
    except (BotoCoreError, OSError):
        raise ObjectStorageError('Private object storage download failed.') from None
    finally:
        body.close()


@contextmanager
def uploaded_object(bucket, key, body, kind):
    request('put_object', Bucket=bucket, Key=key, Body=body, ContentType=MIME[kind])
    try:
        yield key
    except BaseException as error:
        # A disconnected database may have committed the reference before losing its reply.
        if isinstance(error, DBAPIError) and error.connection_invalidated:
            logger.warning('Kept a private object because database commit status is unknown.')
        else:
            try:
                request('delete_object', Bucket=bucket, Key=key)
            except ObjectStorageError:
                logger.warning('Could not clean up an unpublished storage object.')
        raise


@contextmanager
def store_reports(**artifacts):
    if not enabled():
        yield artifacts
        return
    from contextlib import ExitStack

    with ExitStack() as stack:
        refs = {}
        for kind, data in artifacts.items():
            key = f'generated/{uuid4()}.{kind}'
            stack.enter_context(uploaded_object(REPORT_BUCKET, key, data, kind))
            refs[kind] = REPORT_REFERENCE + key.encode('ascii')
        yield refs


def read_report(value):
    content = bytes(value)
    if not content.startswith(REPORT_REFERENCE):
        return content
    return read(REPORT_BUCKET, content[len(REPORT_REFERENCE):].decode('ascii'))
