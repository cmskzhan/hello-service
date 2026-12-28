import os

from mega.errors import RequestError, ValidationError

from dataStorage2megaNZ import MegaNZClient


def run_mega_demo():
    # Retrieve credentials from environment variables for security
    email = os.getenv("MEGA_EMAIL")
    password = os.getenv("MEGA_PASSWORD")

    if not email or not password:
        print("Error: MEGA_EMAIL and MEGA_PASSWORD environment variables must be set.")
        return

    # 1. Initialize the client
    client = MegaNZClient(email, password)

    try:
        # 2. Login
        client.login()

        # 3. List files
        client.list_files()

        # 4. Example Download (commented out by default)
        # client.download('example_file.txt')

    except (RequestError, ValidationError, RuntimeError, ValueError, OSError) as e:
        print(f"An error occurred: {e}")


if __name__ == "__main__":
    run_mega_demo()
