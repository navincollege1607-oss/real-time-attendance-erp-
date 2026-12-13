
from getpass import getpass

from werkzeug.security import check_password_hash
from database.mysql_auth import get_user_by_username

username = input("Enter your login username: ").strip()
password = getpass("Enter your login password: ")

try:
    user = get_user_by_username(username)

    if user is None:
        print("\nRESULT: Username not found in MySQL.")
    else:
        print("\nUsername found:", user["username"])
        print("Role:", user["role"])
        print("Hash exists:", bool(user["password_hash"]))

        valid = check_password_hash(
            user["password_hash"],
            password
        )

        print(
            "Password verification:",
            "SUCCESS" if valid else "FAILED"
        )

except Exception as error:
    print("\nDATABASE ERROR:", error)
