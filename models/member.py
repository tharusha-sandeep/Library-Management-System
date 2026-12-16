class Member:

    def __init__(self, member_id, name, email):
        self.member_id = member_id
        self.name = name
        self.email = email
        self.borrowed_books = []

    def borrow_book(self, book):
        if book.borrow():
            self.borrowed_books.append(book)
            return True

        return False

    def return_book(self, book_id):

        for book in self.borrowed_books:
            if book.book_id == book_id:

                if book.return_book():
                    self.borrowed_books.remove(book)
                    return True

        return False

    def display_info(self):

        return(
            f"Member ID: {self.member_id} | "
            f"Name: {self.name} | "
            f"Email: {self.email} | "
            f"Borrowed Books: {len(self.borrowed_books)}"
        )