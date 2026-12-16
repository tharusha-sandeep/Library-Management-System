
import uuid

from database import initialize_database
from models.book import Book
from models.member import Member

from repositories.book_repository import BookRepository
from repositories.member_repository import MemberRepository
from repositories.borrowing_repository import BorrowingRepository


# Initialize database
initialize_database()

# Generate unique test data
test_id = uuid.uuid4().hex[:8]


# Create a test book
book = Book(
    0,
    "Python Database Programming",
    "John Smith",
    f"ISBN-{test_id}"
)

book_id = BookRepository.add_book(book)


# Create a test member
member = Member(
    0,
    "Test Member",
    f"member-{test_id}@example.com"
)

member_id = MemberRepository.add_member(member)


print("\n========== BORROWING TEST ==========")

# Borrow the book
result = BorrowingRepository.borrow_book(
    member_id,
    book_id
)

print("Borrow result:", result)


# Try borrowing the same book again
result = BorrowingRepository.borrow_book(
    member_id,
    book_id
)

print("Second borrow attempt:", result)


# Check active borrowings
print("\nACTIVE BORROWINGS")

for record in BorrowingRepository.get_active_borrowings():
    print(record)


# Return the book
result = BorrowingRepository.return_book(
    member_id,
    book_id
)

print("\nReturn result:", result)


# Try returning it again
result = BorrowingRepository.return_book(
    member_id,
    book_id
)

print("Second return attempt:", result)


# Display complete borrowing history
print("\nBORROWING HISTORY")

for record in BorrowingRepository.get_borrowing_history():
    print(record)


# Verify book availability
print("\nBOOK AVAILABILITY")

updated_book = BookRepository.get_book_by_id(book_id)

print("Available:", updated_book["is_available"])


print("\nBORROWING TEST COMPLETED!")
