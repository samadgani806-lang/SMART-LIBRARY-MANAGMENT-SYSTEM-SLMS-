from SERVICES.EDIT_BOOK_SERVICE import *
from config import *
def return_book():
     books = load_data(BOOKS_FILE)
     book_id = input("Enter the ID of the book you want to return: ")
     for book in books:
        if book["ID"] == book_id:
            books.remove(book)
            save_data(BOOKS_FILE, books)
            print("Book returned successfully.")
            return
     print("Book not found.")
