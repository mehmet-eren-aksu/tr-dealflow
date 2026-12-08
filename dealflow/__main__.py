from dotenv import find_dotenv, load_dotenv

# Read .env from the current folder before the modules below read their settings.
load_dotenv(find_dotenv(usecwd=True))

from .cli import main  # noqa: E402

main()
