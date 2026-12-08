from database.connection import get_connection


def main():
    connection = None

    try:
        connection = get_connection()
        print("Connected to the ResQAI MySQL database successfully!")

    except Exception as error:
        print("Database connection failed:", error)

    finally:
        if connection is not None:
            connection.close()


if __name__ == "__main__":
    main()