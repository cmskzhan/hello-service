import logging
import os

from mega import Mega
from mega.errors import RequestError, ValidationError

logger = logging.getLogger(__name__)


class MegaNotLoggedInError(RuntimeError):
    """Raised when an operation requires an authenticated MEGA session."""


MEGA_EXCEPTIONS = (
    MegaNotLoggedInError,
    RequestError,
    ValidationError,
    RuntimeError,
    ValueError,
    OSError,
)


class MegaNZClient:
    """
    A reusable client for interacting with MEGA.nz storage.
    """

    def __init__(self, email=None, password=None):
        self.email = email
        self.password = password
        self.mega = Mega()
        self.m = None

    def login(self, email=None, password=None):
        """
        Logs into MEGA. Email and password can be provided here or in __init__.
        """
        if email:
            self.email = email
        if password:
            self.password = password

        if not self.email or not self.password:
            raise ValueError("Email and password are required for login.")

        logger.info("Logging into MEGA as %s...", self.email)
        try:
            self.m = self.mega.login(self.email, self.password)
            logger.info("Successfully logged in!")
            return self.m
        except (
            RequestError,
            ValidationError,
            RuntimeError,
            ValueError,
            OSError,
        ) as exc:
            logger.error("Login failed: %s", exc)
            raise

    def list_files(self):
        """
        Lists files currently in the MEGA account.
        """
        if not self.m:
            raise MegaNotLoggedInError("Please login first by calling login().")

        logger.info("--- Your MEGA Files ---")
        files = self.m.get_files()
        for file_id, file_info in files.items():
            # Extract filename from metadata 'a' -> 'n'
            file_name = file_info.get("a", {}).get("n")
            is_folder = file_info.get("t") == 1
            if file_name:
                suffix = "/" if is_folder else ""
                logger.info("- %s%s (ID: %s)", file_name, suffix, file_id)
        logger.info("-----------------------\n")

    def upload(self, local_file_path, destination_folder_name=None):
        """
        Uploads a local file to MEGA.
        """
        if not self.m:
            raise MegaNotLoggedInError("Please login first by calling login().")

        handle = None
        if destination_folder_name:
            # If the user passed a handle directly (8 chars usually), try it
            # But mostly they pass names. Resolve name to handle.
            node = self.m.find(destination_folder_name)
            if node and isinstance(node, tuple):
                handle = node[0]
            else:
                # Check if it might be a handle already (though risky to guess)
                # If m.get_node(destination_folder_name) works, then it's a handle
                try:
                    # Just in case they passed a handle
                    if self.m.get_node(destination_folder_name):
                        handle = destination_folder_name
                except (
                    RequestError,
                    ValidationError,
                    KeyError,
                    ValueError,
                    RuntimeError,
                ) as exc:
                    logger.debug(
                        "Could not resolve folder %s as a node: %s",
                        destination_folder_name,
                        exc,
                    )

                if not handle:
                    logger.warning(
                        "Folder '%s' not found. Uploading to root.",
                        destination_folder_name,
                    )

        target_dest = destination_folder_name if handle else "root"
        logger.info(
            "Uploading '%s' to %s on MEGA %s account...",
            local_file_path,
            target_dest,
            self.email,
        )
        try:
            uploaded_file = self.m.upload(local_file_path, handle)
            logger.info("Upload complete!")
            return uploaded_file
        except (
            RequestError,
            ValidationError,
            RuntimeError,
            ValueError,
            OSError,
        ) as exc:
            logger.error("Upload failed: %s", exc)
            raise

    def download(self, filename, dest_path=None):
        """
        Downloads a file from MEGA by its name.
        """
        if not self.m:
            raise MegaNotLoggedInError("Please login first by calling login().")

        logger.info("Attempting to download '%s' from MEGA...", filename)
        try:
            # find_by_name returns the file node if found, or None
            file_node = self.m.find(filename)
            if file_node:
                downloaded_path = self.m.download(file_node, dest_path)
                logger.info("Download complete! Saved to: %s", downloaded_path)
                return downloaded_path
            else:
                logger.error("File '%s' not found in your MEGA storage.", filename)
                return None
        except (
            RequestError,
            ValidationError,
            RuntimeError,
            ValueError,
            OSError,
        ) as exc:
            logger.error("Download failed: %s", exc)
            raise

    def troubleshoot(self):
        """
        Runs detailed troubleshooting logic for login issues.
        """
        logging.basicConfig(level=logging.DEBUG)
        logger.info("--- Starting Troubleshooting for %s ---", self.email)
        try:
            self.login()
            logger.info("Login Successful!")
        except MEGA_EXCEPTIONS as exc:
            logger.error("\n--- ERROR ANALYSIS ---")
            logger.error("Error Type: %s", type(exc).__name__)
            logger.error("Error Message: %s", exc)
            logger.error("\nPossible Causes:")
            logger.error("1. IP Block: MEGA may be blocking your current network.")
            logger.error("2. 2FA: Two-Factor Authentication may be enabled.")
            logger.error(
                "3. Maintenance: The MEGA API endpoint may be temporarily down."
            )
            if "Expecting value" in str(exc):
                logger.error(
                    "\nTechnical Detail: The server sent a non-JSON response. "
                    "Check DEBUG logs."
                )


if __name__ == "__main__":
    email = os.getenv("MEGA_EMAIL")
    password = os.getenv("MEGA_PASSWORD")

    if email and password:
        client = MegaNZClient(email, password)
        try:
            client.login()
            client.list_files()
            # Ensure the path is correct if run from root
            path = (
                "telegram/requirement.txt"
                if not os.path.exists("requirement.txt")
                else "requirement.txt"
            )
            client.upload(path, "news")
            # client.download("test.txt")
        except MEGA_EXCEPTIONS:
            client.troubleshoot()
    else:
        print("Usage: Set MEGA_EMAIL and MEGA_PASSWORD to run example.")
