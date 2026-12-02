"""Console interface backed by the same SQLite database as FastAPI."""
from sqlalchemy.exc import SQLAlchemyError
from models import ResearchProject
import sqlite_repository as repo
from text_processor import save_project_chunks

ERRORS = (OSError, ValueError, KeyError, TypeError, SQLAlchemyError)


def welcome():
    print("=" * 40)
    print("       AI RESEARCH ASSISTANT")
    print("=" * 40)
    print("Welcome to your research workspace!")
    print("Version: 1.0")
    print("Developed by Muhammad")


def show_menu():
    print("\n" + "=" * 40)
    print("MAIN MENU")
    print("1. Create Research Project")
    print("2. View Research Projects")
    print("3. Manage Documents")
    print("4. Ask AI a Question")
    print("5. Generate Research Report")
    print("6. Exit")


def create_project():
    title = input("Enter project title: ").strip()
    topic = input("Enter research topic: ").strip()
    description = input("Enter project description: ").strip()
    try:
        project = repo.create_project(title, topic, description)
    except ERRORS as error:
        print(f"Could not create project: {error}")
        return
    print("\nResearch project created successfully!")
    print(f"Project ID: {project['id']}")
    print(f"Created at: {project['created_at']}")


def view_projects():
    try:
        projects = repo.load_projects()
        print(f"Total research projects: {len(projects)}")
        if not projects:
            print("No research projects found.")
        for number, data in enumerate(projects, start=1):
            print(f"\nProject {number}")
            ResearchProject.from_dict(data).display()
    except ERRORS as error:
        print(f"Could not load projects: {error}")


def select_project() -> ResearchProject | None:
    try:
        projects = repo.load_projects()
        if not projects:
            print("Create a research project first.")
            return None
        for number, project in enumerate(projects, start=1):
            print(f"{number}. {project['title']}")
        print("0. Cancel")
        choice = int(input("Select project: ").strip())
        if choice == 0:
            return None
        if not 1 <= choice <= len(projects):
            print("Invalid project selection.")
            return None
        return ResearchProject.from_dict(projects[choice - 1])
    except ERRORS as error:
        print(f"Could not select project: {error}")
        return None


def upload_pdf():
    project = select_project()
    if not isinstance(project, ResearchProject):
        return
    file_path = input("Enter PDF file path: ").strip().strip('"').strip("'")
    if not file_path:
        print("A file path is required.")
        return
    try:
        document = repo.upload_document(project.id, file_path)
    except ERRORS as error:
        print(f"Upload failed: {error}")
        return
    print("\nDocument uploaded successfully!")
    print(f"Document ID: {document['id']}")
    print(f"File name: {document['file_name']}")
    print(f"Title: {document['title']}")
    print(f"Author: {document['author']}")
    print(f"Total pages: {document['page_count']}")
    print(f"Extracted characters: {sum(len(p['text']) for p in document['pages'])}")


def view_documents():
    project = select_project()
    if not isinstance(project, ResearchProject):
        return
    try:
        documents = repo.get_project_documents(project.id)
    except ERRORS as error:
        print(f"Could not load documents: {error}")
        return
    print(f"Research project: {project.title}")
    print(f"Total documents: {len(documents)}")
    for number, document in enumerate(documents, start=1):
        print(f"\nDocument {number}")
        for key in ("id", "file_name", "title", "author", "page_count", "uploaded_at", "stored_path"):
            print(f"{key}: {document[key]}")


def process_documents():
    project = select_project()
    if not isinstance(project, ResearchProject):
        return
    try:
        chunks = save_project_chunks(project.id)
    except ERRORS as error:
        print(f"Processing failed: {error}")
        return
    print("\nDocuments processed successfully!")
    print(f"Total chunks: {len(chunks)}")
    print("\nFIRST CHUNK PREVIEW")
    first = chunks[0]
    print(f"File: {first['file_name']}")
    print(f"Page: {first['page_number']}")
    print(f"Words: {first['word_count']}")
    print(first["text"])


def manage_documents():
    while True:
        print("\nDOCUMENT MANAGEMENT")
        print("1. Upload PDF Document")
        print("2. View Project Documents")
        print("3. Process Research Documents")
        print("4. Return to Main Menu")
        choice = input("Enter your choice: ").strip()
        if choice == "1":
            upload_pdf()
        elif choice == "2":
            view_documents()
        elif choice == "3":
            process_documents()
        elif choice == "4":
            return
        else:
            print("Invalid choice. Please try again.")


def handle_choice() -> bool:
    choice = input("Enter your choice: ").strip()
    if choice == "1":
        create_project()
    elif choice == "2":
        view_projects()
    elif choice == "3":
        manage_documents()
    elif choice == "4":
        print("Open the web dashboard at http://127.0.0.1:8000/dashboard to ask AI questions.")
    elif choice == "5":
        print("Open the web dashboard at http://127.0.0.1:8000/dashboard to export reports.")
    elif choice == "6":
        print("Exiting AI Research Assistant...")
        return False
    else:
        print("Invalid choice. Please try again.")
    return True


def main():
    try:
        repo.load_projects()
    except ERRORS as error:
        print(f"Could not load projects: {error}")
        print("Application stopped to protect your saved data.")
        return
    welcome()
    while True:
        show_menu()
        if not handle_choice():
            break


if __name__ == "__main__":
    main()
