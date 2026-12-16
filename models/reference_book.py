from models.book import Book

class ReferenceBook(Book):

    def __init__(self, book_id, title, author, isbn):
        super().__init__(book_id, title, author, isbn)

    def borrow(self):
        print("Reference books cannot be borrowed.")
        return False


