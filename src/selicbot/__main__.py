
import argparse
import platform
import sys

from selicbot import __version__


def get_runtime_info() -> dict:
    return {
        "version": __version__,
        "python": platform.python_version(),
        "system": platform.system(),
        "architecture": platform.machine(),
        "executable": sys.executable,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="SelicBot - Embedded Economic AI Agent"
    )

    parser.add_argument(
        "--version",
        action="version",
        version=f"SelicBot {__version__}",
    )

    parser.add_argument(
        "--info",
        action="store_true",
        help="Display runtime information",
    )

    args = parser.parse_args()

    if args.info:
        print("===== SELICBOT RUNTIME =====")

        for key, value in get_runtime_info().items():
            print(f"{key.capitalize():<15}: {value}")

        print("============================")
        return

    parser.print_help()


if __name__ == "__main__":
    main()
