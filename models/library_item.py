from abc import ABC, abstractmethod

class LibraryItem(ABC):

    @abstractmethod
    def borrow(self):
        pass


    @abstractmethod
    def return_book(self):
        pass

    @abstractmethod
    def display_info(self):
        pass

    