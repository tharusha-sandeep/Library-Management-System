from models.library_item import LibraryItem


class Book(LibraryItem):

    def __init__(self, book_id, title, author, isbn):
        self.book_id = book_id
        self.title = title
        self.author = author
        self.isbn = isbn
        self.__is_available = True

    @property
    def is_available(self):
        return self.__is_available

    def borrow(self):
        if self.__is_available:
            self.__is_available = False
            return True

        return False

    def return_book(self):
        if not self.__is_available:
            self.__is_available =True
            return True

        return False

    def display_info(self):
        status = "Available" if self.__is_available else "Borrowed"

        return (
            f"ID: {self.book_id} | "
            f"Title: {self.title} | "
            f"Author: {self.author} | "
            f"Status: {status}"
        )


        