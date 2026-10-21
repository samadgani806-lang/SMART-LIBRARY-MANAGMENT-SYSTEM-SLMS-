from SERVICES.BOOK_SERVICE import BOOKS_FILE
import json



def Borrow_books():
    print ("BORROW BOOKS")
    print ("-"*20)

    print("1. Add Member")
    print("2. View Member")
    print("3. Edit Member")
    print("4. Delete Member")
    print("5. Back")

    choice = input("\nChoose an option: ")

    if choice == "1":
        add_member()

    elif choice == "2":
        view_member()

    elif choice == "3":
            edit_member()

        elif choice == "4":
            delete_member()

        elif choice == "5":
            break

        else:
            print("\nInvalid Option.")

        input("\nPress Enter to continue...")






