from models.library_item import LibraryItem
from models.reference_book import ReferenceBook
from models.book import Book
from models.member import Member
from models.library import Library


# Create a library object
library = Library("LibraHub Library")


# Create book objects
book1 = Book(
    1,
    "Python Programming",
    "John Smith",
    "ISBN001"
)

book2 = Book(
    2,
    "Clean Code",
    "Robert Martin",
    "ISBN002"
)


# Create a member object
member1 = Member(
    101,
    "Kasun Perera",
    "kasun@example.com"
)


# Add books and register member
print("Add book 1:", library.add_book(book1))
print("Add book 2:", library.add_book(book2))

print(
    "Register member:",
    library.register_member(member1)
)


# Borrow a book
print(
    "Borrow book:",
    library.borrow_book(101, 1)
)


# Display information
print("\nBOOK DETAILS")
library.display_books()

print("\nMEMBER DETAILS")
library.display_members()


# Return the book
print(
    "\nReturn book:",
    library.return_book(101, 1)
)


# Display updated information
print("\nUPDATED BOOK DETAILS")
library.display_books()

print("\nUPDATED MEMBER DETAILS")
library.display_members()


print("\nINHERITANCE AND POLYMORPHISM TEST")

normal_book = Book(
    3,
    "Introduction to Python",
    "John Smith",
    "ISBN003"
)

reference_book = ReferenceBook(
    4,
    "Oxford Dictionary",
    "Oxford Editors",
    "ISBN004"
)

print("Normal book borrowing:")
print(normal_book.borrow())

print("\nReference book borrowing:")
print(reference_book.borrow())

library.add_book(reference_book)

print("\nTrying to borrow a reference book:")
print(library.borrow_book(101, 4))



print("\nABSTRACTION TEST")

try:
    item = LibraryItem()
except TypeError as error:
    print("Cannot create LibraryItem directly.")
    print("Reason:", error)


book = Book(
    5,
    "Learning Python",
    "Mark Lutz",
    "ISBN005"
)

print("\nCreating a Book object:")
print(book.display_info())
