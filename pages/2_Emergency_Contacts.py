
import streamlit as st
import sqlite3
import os

st.set_page_config(
    page_title="Emergency Contacts",
    page_icon="📞",
    layout="centered"
)

# Database location: main project folder
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "raksha_contacts.db")

# Create database and table
def create_table():
    conn = sqlite3.connect(DB_PATH)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS contacts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            phone TEXT NOT NULL,
            relation TEXT NOT NULL
        )
    """)

    conn.commit()
    conn.close()


# Add contact
def add_contact(name, phone, relation):
    conn = sqlite3.connect(DB_PATH)

    conn.execute(
        "INSERT INTO contacts (name, phone, relation) VALUES (?, ?, ?)",
        (name, phone, relation)
    )

    conn.commit()
    conn.close()


# Get all contacts
def get_contacts():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute(
        "SELECT id, name, phone, relation FROM contacts ORDER BY id DESC"
    )

    contacts = cursor.fetchall()
    conn.close()

    return contacts


# Delete contact
def delete_contact(contact_id):
    conn = sqlite3.connect(DB_PATH)

    conn.execute(
        "DELETE FROM contacts WHERE id = ?",
        (contact_id,)
    )

    conn.commit()
    conn.close()


# Initialize database
create_table()

st.title("📞 Emergency Contacts")
st.subheader("Your Trusted Contacts")

st.info(
    "Prototype: Contacts are stored in a local SQLite database."
)

# Add contact form
st.subheader("Add a New Contact")

with st.form("contact_form"):

    name = st.text_input("Contact Name")

    phone = st.text_input(
        "Phone Number",
        max_chars=15
    )

    relation = st.selectbox(
        "Relationship",
        ["Family", "Friend", "Relative", "Other"]
    )

    submitted = st.form_submit_button("Add Contact")

    if submitted:

        if not name.strip() or not phone.strip():
            st.warning("Please enter name and phone number.")

        elif not phone.strip().replace("+", "").isdigit():
            st.error("Enter a valid phone number.")

        else:
            add_contact(
                name.strip(),
                phone.strip(),
                relation
            )

            st.success("Contact saved in database!")
            st.rerun()


# Display saved contacts
st.divider()
st.subheader("Saved Contacts")

contacts = get_contacts()

if contacts:

    for contact in contacts:

        contact_id, name, phone, relation = contact

        with st.container(border=True):

            st.write(f"**Name:** {name}")
            st.write(f"**Phone:** {phone}")
            st.write(f"**Relation:** {relation}")

            if st.button(
                "Remove Contact",
                key=f"remove_{contact_id}"
            ):

                delete_contact(contact_id)

                st.success("Contact removed!")
                st.rerun()

else:
    st.info("No contacts saved yet.")
