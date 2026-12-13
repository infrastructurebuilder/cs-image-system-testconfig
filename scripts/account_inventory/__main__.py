"""``python -m account_inventory``: the command ``scripts/inventory`` runs."""

import sys

from account_inventory.cli import main

if __name__ == "__main__":
    sys.exit(main())
