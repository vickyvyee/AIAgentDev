import app


def main():
    demo = app.build_app()
    assert demo is not None
    print("Blocks constructed successfully")


if __name__ == "__main__":
    main()
