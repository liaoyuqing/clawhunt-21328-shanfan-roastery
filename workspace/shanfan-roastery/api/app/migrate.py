from . import migrations


def main() -> None:
    migrations.ensure_schema()
    print("migrations applied")


if __name__ == "__main__":
    main()
