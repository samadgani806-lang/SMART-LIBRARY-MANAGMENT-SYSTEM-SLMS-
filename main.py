from SERVICES.RETURN_BOOK import *
from UTILES.ABOUT_US import *
from UTILES.CONSTANT import *
from config import MEMBERS_FILE
from SERVICES.MEMBER_SERVICE import *
from UTILES.HELPER import *
from SERVICES.BOOK_SERVICE import *
from config import BOOKS_FILE
from SERVICES.STORAGE_SERVICE import *
from UTILES.MENU import *

#create a json file
#Function to create ID


#json function

                                                             

owner()

#mnu

#main mnu
while True:
   clearscreen()
   show_header()
   show_menu()
     
   
   choice  = input("Choose an option. ")
   if choice  == "1":
      book_management_menu()
   elif choice  == "2":
      member_management_menu()
   elif  choice  == "3":
      print ("Borrow Book")
   elif choice  == "4":
        return_book_menu
   elif choice  == "5":
      print ("Search")
   elif choice  == "7":
      print ("Report")
   elif choice  == "8":
      print ("Backup Database")
   elif choice  == "9":
      about_us()
   elif choice  == "10":
      print ("Exit")
      print ("Thank you for using SLMS")
      break
   else:
      print ("Invalid Option")


   input("press Enter to continue......."),

    
   

