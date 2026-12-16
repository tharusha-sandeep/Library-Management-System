
import uuid

from database import initialize_database
from models.book import Book
from models.member import Member

from repositories.book_repository import BookRepository
from repositories.member_repository import MemberRepository


# Initialize database
initialize_database()


# Generate unique test values so the test can be run again
test_id = uuid.uuid4().hex[:8]


print("\n========== BOOK CRUD TEST ==========")

# CREATE
book = Book(
    0,
    "Python Programming",
    "John Smith",
    f"ISBN-{test_id}"
)

book_id = BookRepository.add_book(book)

print("Book added. ID:", book_id)


# READ ALL
print("\nAll books:")

for item in BookRepository.get_all_books():
    print(item)


# READ ONE
print("\nSearch by ID:")
print(BookRepository.get_book_by_id(book_id))


# SEARCH
print("\nSearch by title:")
print(BookRepository.search_books("Python"))


# UPDATE
updated = BookRepository.update_book(
    book_id,
    "Advanced Python Programming",
    "John Smith",
    f"ISBN-{test_id}"
)

print("\nBook updated:", updated)


# VERIFY UPDATE
print(BookRepository.get_book_by_id(book_id))


# DELETE
deleted = BookRepository.delete_book(book_id)

print("\nBook deleted:", deleted)


print("\n========== MEMBER CRUD TEST ==========")

# CREATE
member = Member(
    0,
    "Kasun Perera",
    f"kasun-{test_id}@example.com"
)

member_id = MemberRepository.add_member(member)

print("Member added. ID:", member_id)


# READ ALL
print("\nAll members:")

for item in MemberRepository.get_all_members():
    print(item)


# READ ONE
print("\nMember by ID:")
print(MemberRepository.get_member_by_id(member_id))


# UPDATE
updated = MemberRepository.update_member(
    member_id,
    "Kasun Fernando",
    f"kasun-{test_id}@example.com"
)

print("\nMember updated:", updated)


# VERIFY UPDATE
print(MemberRepository.get_member_by_id(member_id))


# DELETE
deleted = MemberRepository.delete_member(member_id)

print("\nMember deleted:", deleted)


print("\nCRUD TEST COMPLETED!")
