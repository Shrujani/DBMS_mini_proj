"""
Streamlit Library Management Frontend

Assumptions:
- MySQL database named LibraryDB exists and the tables/triggers/procs/functions you provided are present.
- The MySQL user credentials below can connect & have privilege to CALL procedures, SELECT, INSERT, UPDATE, DELETE.
- Passwords in DB are stored plaintext (as per your SQL). This app performs plaintext checks; consider hashing for production.

Configure DB connection parameters below before running.
"""

import streamlit as st
import mysql.connector
from mysql.connector import Error
import pandas as pd
from datetime import date, datetime

# ---------------------------
# Configuration - MODIFY HERE
# ---------------------------
DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "Frozen@9019",  # change
    "database": "LibraryDB",
    "port": 3306
}
# ---------------------------


# ---------- Database helpers ----------
def get_conn():
    """Return a new DB connection."""
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        return conn
    except Error as e:
        st.error(f"Database connection error: {e}")
        return None


def fetch_df(query, params=None):
    conn = get_conn()
    if not conn:
        return pd.DataFrame()
    try:
        df = pd.read_sql(query, conn, params=params)
        return df
    except Exception as e:
        st.error(f"Query error: {e}")
        return pd.DataFrame()
    finally:
        conn.close()


def execute(query, params=None, commit=True):
    conn = get_conn()
    if not conn:
        return False, "No DB connection"
    try:
        cur = conn.cursor()
        cur.execute(query, params or ())
        if commit:
            conn.commit()
        return True, None
    except Exception as e:
        if conn:
            conn.rollback()
        return False, str(e)
    finally:
        if cur:
            cur.close()
        conn.close()


def call_procedure(proc_name, args):
    """Call stored procedure and return results (if any)."""
    conn = get_conn()
    if not conn:
        return False, "No DB connection", None
    try:
        cur = conn.cursor()
        cur.callproc(proc_name, args)
        # fetch results if any: after callproc, stored procedure may have produced resultsets in cur.stored_results()
        results = []
        for result in cur.stored_results():
            results.append(result.fetchall())
        conn.commit()
        return True, None, results
    except Exception as e:
        if conn:
            conn.rollback()
        return False, str(e), None
    finally:
        if cur:
            cur.close()
        conn.close()


# ---------- Authentication ----------
if 'user_logged_in' not in st.session_state:
    st.session_state['user_logged_in'] = False
    st.session_state['user_role'] = None  # 'user' or 'librarian'
    st.session_state['user_id'] = None
    st.session_state['username'] = None


def login_user_form():
    st.subheader("User Login")
    with st.form("user_login"):
        email = st.text_input("Email")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Login")
        if submitted:
            conn = get_conn()
            if not conn:
                st.error("DB connection failed")
                return
            try:
                cur = conn.cursor(dictionary=True)
                cur.execute("SELECT user_id, name, email FROM user WHERE email=%s AND contact=%s", (email, password))
                # NOTE: Your provided SQL used contact phone numbers as a value; if you actually stored passwords separately,
                # change this SELECT to check password field. Here we try both: first email/password, then email only assumption.
                row = cur.fetchone()
                if row:
                    st.session_state['user_logged_in'] = True
                    st.session_state['user_role'] = 'user'
                    st.session_state['user_id'] = row['user_id']
                    st.session_state['username'] = row['name']
                    st.success(f"Logged in as user: {row['name']}")
                else:
                    # try using separate password column if not phone matching
                    cur.execute("SELECT user_id, name, email FROM user WHERE email=%s", (email,))
                    row2 = cur.fetchone()
                    if row2:
                        # fallback: no password field → warn user
                        st.warning("No matching credentials found. If you intended to login as librarian use librarian login. For users ensure you're using the stored 'contact' as password if DB was set up that way.")
                    else:
                        st.error("No user found with that email.")
            except Exception as e:
                st.error(f"Login failed: {e}")
            finally:
                cur.close()
                conn.close()


def login_librarian_form():
    st.subheader("Librarian Login")
    with st.form("librarian_login"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Login as Librarian")
        if submitted:
            conn = get_conn()
            if not conn:
                st.error("DB connection failed")
                return
            try:
                cur = conn.cursor(dictionary=True)
                cur.execute("SELECT lib_id, name, username FROM librarian WHERE username=%s AND password=%s", (username, password))
                row = cur.fetchone()
                if row:
                    st.session_state['user_logged_in'] = True
                    st.session_state['user_role'] = 'librarian'
                    st.session_state['user_id'] = row['lib_id']
                    st.session_state['username'] = row['name']
                    st.success(f"Logged in as librarian: {row['name']}")
                else:
                    st.error("Invalid librarian credentials.")
            except Exception as e:
                st.error(f"Login failed: {e}")
            finally:
                cur.close()
                conn.close()


# ---------- UI Layout ----------
st.title("📚 Library Management ")

if not st.session_state['user_logged_in']:
    st.info("Login as a User or Librarian to use the system.")
    col1, col2 = st.columns(2)
    with col1:
        login_user_form()
    with col2:
        login_librarian_form()

    st.markdown("---")
    st.subheader("Browse library (read-only)")
    books_df = fetch_df("SELECT book_id, title, author, category, quantity, shelf_no, isbn FROM book")
    st.dataframe(books_df)
    st.markdown("Search by title/author:")
    q = st.text_input("Search text")
    if q:
        qlike = f"%{q}%"
        df = fetch_df("SELECT book_id, title, author, category, quantity, shelf_no, isbn FROM book WHERE title LIKE %s OR author LIKE %s", params=(qlike, qlike))
        st.dataframe(df)
else:
    st.sidebar.write(f"Logged in as: **{st.session_state['username']}** ({st.session_state['user_role']})")
    if st.sidebar.button("Logout"):
        st.session_state['user_logged_in'] = False
        st.session_state['user_role'] = None
        st.session_state['username'] = None
        st.session_state['user_id'] = None
        st.rerun()


    role = st.session_state['user_role']

    if role == 'librarian':
        st.header("Librarian Dashboard")
        tabs = st.tabs(["Books", "Users", "Transactions", "E-Resources", "Feedback", "Utilities"])
        # ---------------- Books Tab ----------------
        with tabs[0]:
            st.subheader("Books Catalog")
            books_df = fetch_df("SELECT book_id, title, author, category, quantity, shelf_no, isbn FROM book")
            st.dataframe(books_df)

            st.markdown("**Add a book**")
            with st.form("add_book"):
                title = st.text_input("Title")
                author = st.text_input("Author")
                category = st.text_input("Category")
                quantity = st.number_input("Quantity", min_value=0, value=1, step=1)
                shelf_no = st.text_input("Shelf no")
                isbn = st.text_input("ISBN")
                submitted = st.form_submit_button("Add Book")
                if submitted:
                    ok, err = execute(
                        "INSERT INTO book (title, author, category, quantity, shelf_no, isbn) VALUES (%s,%s,%s,%s,%s,%s)",
                        (title, author, category, quantity, shelf_no, isbn)
                    )
                    if ok:
                        st.success("Book added.")
                    else:
                        st.error(f"Failed to add book: {err}")

            st.markdown("**Remove a book**")
            with st.form("remove_book"):
                rem_id = st.number_input("Book ID to remove", min_value=1, step=1)
                submitted2 = st.form_submit_button("Remove Book")
                if submitted2:
                    ok, err = execute("DELETE FROM book WHERE book_id=%s", (rem_id,))
                    if ok:
                        st.success("Book removed.")
                    else:
                        st.error(f"Failed to remove book: {err}")

        # ---------------- Users Tab ----------------
        with tabs[1]:
            st.subheader("Users")
            users_df = fetch_df("SELECT user_id, name, email, contact, membership_status FROM user")
            st.dataframe(users_df)

            st.markdown("**Add user**")
            with st.form("add_user"):
                name = st.text_input("Name", key="add_user_name")
                email = st.text_input("Email", key="add_user_email")
                contact = st.text_input("Contact (phone or password)", key="add_user_contact")
                membership = st.selectbox("Membership status", ["Active", "Inactive", "Banned"])
                sub = st.form_submit_button("Add User")
                if sub:
                    ok, err = execute(
                        "INSERT INTO user (name, email, contact, membership_status) VALUES (%s,%s,%s,%s)",
                        (name, email, contact, membership)
                    )
                    if ok:
                        st.success("User added.")
                    else:
                        st.error(f"Failed to add user: {err}")

            st.markdown("**Remove user**")
            with st.form("remove_user"):
                rem_user_id = st.number_input("User ID to remove", min_value=1, step=1)
                sub2 = st.form_submit_button("Remove User")
                if sub2:
                    ok, err = execute("DELETE FROM user WHERE user_id=%s", (rem_user_id,))
                    if ok:
                        st.success("User removed (and related feedback/transactions cascaded if FK configured).")
                    else:
                        st.error(f"Failed to remove user: {err}")

        # ---------------- Transactions Tab ----------------
        with tabs[2]:
            st.subheader("Transactions")
            trans_df = fetch_df("SELECT * FROM transaction ORDER BY transaction_id DESC")
            st.dataframe(trans_df)

            st.markdown("**Issue a book (call stored procedure IssueBook)**")
            with st.form("issue_book"):
                p_user_id = st.number_input("User ID", min_value=1, step=1, value=1)
                p_book_id = st.number_input("Book ID", min_value=1, step=1, value=1)
                p_lib_id = st.number_input("Librarian ID", min_value=1, step=1, value=st.session_state['user_id'] or 1)
                date_issued = st.date_input("Date Issued", value=date.today())
                due_date = st.date_input("Due Date", value=date.today())
                subi = st.form_submit_button("Issue Book")
                if subi:
                    # CALL IssueBook(p_user_id, p_book_id, p_lib_id, p_date_issued, p_due_date)
                    # MySQL stored proc expects DATE types; pass python date as string
                    ok, err, res = call_procedure('IssueBook', (int(p_user_id), int(p_book_id), int(p_lib_id), date_issued.strftime("%Y-%m-%d"), due_date.strftime("%Y-%m-%d")))
                    if ok:
                        st.success("Procedure IssueBook called successfully. Triggers should adjust book quantity.")
                    else:
                        st.error(f"IssueBook failed: {err}")

            st.markdown("**Return a book (call stored procedure ReturnBook)**")
            with st.form("return_book"):
                p_transaction_id = st.number_input("Transaction ID", min_value=1, step=1)
                p_return_date = st.date_input("Return Date", value=date.today())
                subr = st.form_submit_button("Return Book")
                if subr:
                    ok, err, res = call_procedure('ReturnBook', (int(p_transaction_id), p_return_date.strftime("%Y-%m-%d")))
                    if ok:
                        st.success("ReturnBook called. Triggers will increase book quantity if return_date set.")
                    else:
                        st.error(f"ReturnBook failed: {err}")

            st.markdown("**Calculate fine for a transaction (calls function)**")
            with st.form("calc_fine"):
                t_id = st.number_input("Transaction ID for fine", min_value=1, step=1)
                subf = st.form_submit_button("Calculate Fine")
                if subf:
                    conn = get_conn()
                    if not conn:
                        st.error("DB connection failed")
                    else:
                        try:
                            cur = conn.cursor()
                            cur.execute("SELECT CalculateFine(%s)", (int(t_id),))
                            val = cur.fetchone()
                            if val:
                                st.info(f"Fine: ₹{val[0]:.2f}")
                            else:
                                st.info("No fine or transaction not found.")
                        except Exception as e:
                            st.error(f"Error calling function: {e}")
                        finally:
                            cur.close()
                            conn.close()

        # ---------------- E-Resources Tab ----------------
        with tabs[3]:
            st.subheader("E-Resources")
            eres_df = fetch_df("SELECT * FROM e_resource")
            st.dataframe(eres_df)

            st.markdown("**Add E-Resource**")
            with st.form("add_eres"):
                title = st.text_input("Title")
                rtype = st.text_input("Type (PDF/Video/E-Book)")
                lic = st.selectbox("License status", ["Valid", "Expired"])
                ac = st.number_input("Access count", min_value=0, value=0, step=1)
                suber = st.form_submit_button("Add Resource")
                if suber:
                    ok, err = execute("INSERT INTO e_resource (title, type, license_status, access_count) VALUES (%s,%s,%s,%s)", (title, rtype, lic, int(ac)))
                    if ok:
                        st.success("E-Resource added.")
                    else:
                        st.error(f"Failed to add: {err}")

        # ---------------- Feedback Tab ----------------
        with tabs[4]:
            st.subheader("Feedback")
            fb_df = fetch_df("SELECT * FROM feedback")
            st.dataframe(fb_df)

            st.markdown("**Add feedback on behalf of user**")
            with st.form("add_feedback"):
                u_id = st.number_input("User ID", min_value=1, step=1)
                rating = st.slider("Rating (1-5)", 1, 5, 5)
                comments = st.text_area("Comments")
                suggestions = st.text_input("Suggestions")
                subfb = st.form_submit_button("Add Feedback")
                if subfb:
                    ok, err = execute("INSERT INTO feedback (user_id, ratings, comments, suggestions) VALUES (%s,%s,%s,%s)", (int(u_id), int(rating), comments, suggestions))
                    if ok:
                        st.success("Feedback added.")
                    else:
                        st.error(f"Failed to add feedback: {err}")

        # ---------------- Utilities Tab ----------------
        with tabs[5]:
            st.subheader("Utilities")
            st.markdown("**View recent transactions**")
            df_t = fetch_df("SELECT * FROM transaction ORDER BY transaction_id DESC LIMIT 50")
            st.dataframe(df_t)

            st.markdown("**Books low in stock**")
            low = fetch_df("SELECT book_id, title, quantity FROM book WHERE quantity <= 2")
            st.dataframe(low)

    elif role == 'user':
        st.header("User Dashboard")
        st.subheader(f"Welcome, {st.session_state['username']}")

        tabs = st.tabs(["Search Books", "My Transactions", "Give Feedback", "Profile"])
        # ---------------- Search Books ----------------
        with tabs[0]:
            st.subheader("Search / Browse Books")
            q = st.text_input("Search by title or author")
            if q:
                qlike = f"%{q}%"
                df = fetch_df("SELECT book_id, title, author, category, quantity, shelf_no, isbn FROM book WHERE title LIKE %s OR author LIKE %s", params=(qlike, qlike))
            else:
                df = fetch_df("SELECT book_id, title, author, category, quantity, shelf_no, isbn FROM book")
            st.dataframe(df)

            st.markdown("**Request issue**")
            with st.form("user_issue"):
                book_id = st.number_input("Book ID to request", min_value=1, step=1)
                lib_id = st.number_input("Preferred Librarian ID (optional)", min_value=1, step=1, value=1)
                date_issued = st.date_input("Date Issued", value=date.today())
                due_date = st.date_input("Due Date", value=date.today())
                subi = st.form_submit_button("Request Issue")
                if subi:
                    uid = st.session_state['user_id']
                    ok, err, res = call_procedure('IssueBook', (int(uid), int(book_id), int(lib_id), date_issued.strftime("%Y-%m-%d"), due_date.strftime("%Y-%m-%d")))
                    if ok:
                        st.success("Issue requested (procedure called).")
                    else:
                        st.error(f"Issue failed: {err}")

        # ---------------- My Transactions ----------------
        with tabs[1]:
            st.subheader("My Transactions")
            uid = st.session_state['user_id']
            tx = fetch_df("SELECT * FROM transaction WHERE user_id=%s ORDER BY transaction_id DESC", params=(uid,))
            st.dataframe(tx)

            st.markdown("**Return a book**")
            with st.form("user_return"):
                tx_id = st.number_input("Your Transaction ID", min_value=1, step=1)
                ret_date = st.date_input("Return Date", value=date.today())
                subr = st.form_submit_button("Return Book")
                if subr:
                    ok, err, res = call_procedure('ReturnBook', (int(tx_id), ret_date.strftime("%Y-%m-%d")))
                    if ok:
                        st.success("Return requested (procedure called).")
                    else:
                        st.error(f"Return failed: {err}")

            st.markdown("**Check fine for a transaction**")
            with st.form("user_fine"):
                txid = st.number_input("Transaction ID for fine check", min_value=1, step=1)
                subf = st.form_submit_button("Check Fine")
                if subf:
                    conn = get_conn()
                    if not conn:
                        st.error("DB connection failed")
                    else:
                        try:
                            cur = conn.cursor()
                            cur.execute("SELECT CalculateFine(%s)", (int(txid),))
                            val = cur.fetchone()
                            if val:
                                st.info(f"Fine: ₹{val[0]:.2f}")
                            else:
                                st.info("No fine or transaction not found.")
                        except Exception as e:
                            st.error(f"Error calling function: {e}")
                        finally:
                            cur.close()
                            conn.close()

        # ---------------- Give Feedback ----------------
        with tabs[2]:
            st.subheader("Give Feedback")
            with st.form("give_feedback"):
                rating = st.slider("Rating (1-5)", 1, 5, 5)
                comments = st.text_area("Comments")
                suggestions = st.text_input("Suggestions")
                submitted = st.form_submit_button("Submit Feedback")
                if submitted:
                    ok, err = execute("INSERT INTO feedback (user_id, ratings, comments, suggestions) VALUES (%s,%s,%s,%s)", (int(st.session_state['user_id']), int(rating), comments, suggestions))
                    if ok:
                        st.success("Feedback submitted.")
                    else:
                        st.error(f"Failed to submit feedback: {err}")

        # ---------------- Profile ----------------
        with tabs[3]:
            st.subheader("Profile")
            df = fetch_df("SELECT user_id, name, email, contact, membership_status FROM user WHERE user_id=%s", params=(st.session_state['user_id'],))
            st.table(df)
            st.markdown("**Update contact / membership** (limited fields)")
            with st.form("update_profile"):
                contact = st.text_input("Contact (phone / password placeholder)")
                membership = st.selectbox("Membership status", ["Active", "Inactive", "Banned"])
                sub = st.form_submit_button("Update")
                if sub:
                    ok, err = execute("UPDATE user SET contact=%s, membership_status=%s WHERE user_id=%s", (contact, membership, st.session_state['user_id']))
                    if ok:
                        st.success("Profile updated.")
                    else:
                        st.error(f"Update failed: {err}")

# End of file
