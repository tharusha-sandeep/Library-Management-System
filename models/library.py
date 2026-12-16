class Library:

    def __init__(self, name):
        self.name = name
        self.books = {}
        self.members = {}


    def add_book(self, book):

        if book.book_id in self.books:
            return False

        self.books[book.book_id] = book
        return True

    def register_member(self, member):

        if member.member_id in self.members:
            return False

        self.members[member.member_id] = member
        return True

    def borrow_book(self, member_id, book_id):

        member = self.members.get(member_id)
        book = self.books.get(book_id)

        if member is None or book is None:
            return False

        return member.borrow_book(book)

    def return_book(self, member_id, book_id):

        member = self.members.get(member_id)

        if member is None:
            return False

        return member.return_book(book_id)

    def display_books(self):

        for book in self.books.values():
            print(book.display_info())

    def display_members(self):

        for member in self.members.values():
            print(member.display_info())