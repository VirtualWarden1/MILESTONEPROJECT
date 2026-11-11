"""Tkinter interface for Bowling Center Management and League System."""
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from datetime import datetime

import psycopg
from psycopg.rows import dict_row
import os


DB_CONFIG = None


def connect():
    """Connect using credentials entered when the application starts."""
    if DB_CONFIG:
        return psycopg.connect(**DB_CONFIG, row_factory=dict_row)

    # Also allow standard PostgreSQL environment variables when imported elsewhere.
    dsn = os.environ.get("DATABASE_URL")
    if dsn:
        return psycopg.connect(dsn, row_factory=dict_row)
    pg_options = {
        "host": os.environ.get("PGHOST"),
        "port": os.environ.get("PGPORT"),
        "dbname": os.environ.get("PGDATABASE"),
        "user": os.environ.get("PGUSER"),
        "password": os.environ.get("PGPASSWORD"),
    }
    pg_options = {key: value for key, value in pg_options.items() if value}
    return psycopg.connect(**pg_options, row_factory=dict_row)


def get_database_credentials():
    """Prompt for the local PostgreSQL database and login."""
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    database = simpledialog.askstring("PostgreSQL connection", "Database name:", parent=root)
    if not database:
        root.destroy()
        return None
    username = simpledialog.askstring("PostgreSQL connection", "Username:", parent=root)
    if not username:
        root.destroy()
        return None
    password = simpledialog.askstring("PostgreSQL connection", "Password:", show="*", parent=root)
    if password is None:
        root.destroy()
        return None
    root.destroy()
    return {
        "dbname": database.strip(),
        "user": username.strip(),
        "password": password,
        "host": os.environ.get("PGHOST", "localhost"),
        "port": os.environ.get("PGPORT", "5432"),
    }

class BowlingCenterGUI(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Bowling Center Management")
        self.geometry("1050x680")
        self.minsize(850, 560)
        self.configure(padx=14, pady=12)
        ttk.Label(self, text="Bowling Center", font=("Segoe UI", 20, "bold")).pack(anchor="w", pady=(0, 10))
        self.tabs = ttk.Notebook(self)
        self.tabs.pack(fill="both", expand=True)
        self.res_tab = ttk.Frame(self.tabs, padding=10)
        self.league_tab = ttk.Frame(self.tabs, padding=10)
        self.bowler_tab = ttk.Frame(self.tabs, padding=10)
        self.equipment_tab = ttk.Frame(self.tabs, padding=10)
        self.tabs.add(self.res_tab, text="Reservations")
        self.tabs.add(self.league_tab, text="Leagues & Scores")
        self.tabs.add(self.bowler_tab, text="Register Bowler")
        self.tabs.add(self.equipment_tab, text="Equipment")
        self.status = tk.StringVar(value="Ready")
        self.build_reservations()
        self.build_leagues()
        self.build_bowler()
        self.build_equipment()
        ttk.Label(self, textvariable=self.status, relief="sunken", anchor="w", padding=5).pack(fill="x", pady=(8, 0))

    def run_db(self, operation):
        try:
            result = operation()
            self.status.set("Operation completed.")
            return result
        except (psycopg.Error, ValueError, RuntimeError) as exc:
            self.status.set("Operation failed.")
            messagebox.showerror("Could not complete operation", str(exc), parent=self)
            return None

    def form_row(self, parent, row, label, default=""):
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", padx=(0, 8), pady=4)
        entry = ttk.Entry(parent, width=28)
        entry.grid(row=row, column=1, sticky="ew", pady=4)
        if default:
            entry.insert(0, default)
        return entry

    def tree(self, parent, columns, headings):
        frame = ttk.Frame(parent)
        frame.pack(fill="both", expand=True, pady=(8, 0))
        tree = ttk.Treeview(frame, columns=columns, show="headings", height=15)
        for col, heading in zip(columns, headings):
            tree.heading(col, text=heading)
            tree.column(col, width=125, anchor="w")
        yscroll = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        xscroll = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=yscroll.set, xscrollcommand=xscroll.set)
        tree.grid(row=0, column=0, sticky="nsew")
        yscroll.grid(row=0, column=1, sticky="ns")
        xscroll.grid(row=1, column=0, sticky="ew")
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        return tree

    def clear_tree(self, tree):
        tree.delete(*tree.get_children())

    def build_reservations(self):
        bar = ttk.LabelFrame(self.res_tab, text="Find bookings", padding=8)
        bar.pack(fill="x")
        self.r_date = self.form_row(bar, 0, "Date (YYYY-MM-DD)")
        self.r_name = self.form_row(bar, 1, "Customer last name")
        ttk.Button(bar, text="Search", command=self.search_reservations).grid(row=0, column=2, rowspan=2, padx=10)
        self.r_tree = self.tree(self.res_tab,
            ("id", "start", "end", "lanes", "customer", "party", "status"),
            ("Booking ID", "Start", "End", "Lane allocation", "Customer", "Guests", "Status"))
        create = ttk.LabelFrame(self.res_tab, text="Create a booking", padding=8)
        create.pack(fill="x", pady=(10, 0))
        self.r_customer = self.form_row(create, 0, "Customer ID")
        self.r_lane_ids = self.form_row(create, 1, "Lane IDs, comma-separated")
        self.r_start = self.form_row(create, 2, "Start (YYYY-MM-DD HH:MM)")
        self.r_end = self.form_row(create, 3, "End (YYYY-MM-DD HH:MM)")
        self.r_party = self.form_row(create, 4, "Party size (1-12)")
        ttk.Button(create, text="Book lane(s)", command=self.create_reservation).grid(row=0, column=2, rowspan=2, padx=10)
        ttk.Label(create, text="Each lane holds up to 6 guests. Groups of 7-12 need two different lane IDs.", wraplength=380).grid(row=3, column=2, rowspan=2, padx=10, sticky="w")
        self.search_reservations()

    def search_reservations(self):
        date = self.r_date.get().strip() or None
        name = self.r_name.get().strip() or None
        def query():
            with connect() as conn, conn.cursor() as cur:
                cur.execute("""SELECT g.reservation_group_id,min(r.starts_at) AS starts_at,
                              min(r.ends_at) AS ends_at,
                              string_agg('Lane ' || l.lane_number::text || ' (' || r.party_size::text || ')', ', ' ORDER BY l.lane_number) AS lanes,
                              c.first_name || ' ' || c.last_name AS customer,
                              g.total_party_size,g.status
                              FROM reservation_groups g JOIN reservations r USING(reservation_group_id)
                              JOIN customers c ON c.customer_id=g.customer_id JOIN lanes l USING(lane_id)
                              WHERE (%s::date IS NULL OR EXISTS (SELECT 1 FROM reservations rd WHERE rd.reservation_group_id=g.reservation_group_id AND rd.starts_at::date=%s))
                                AND (%s::text IS NULL OR c.last_name ILIKE %s)
                              GROUP BY g.reservation_group_id,c.first_name,c.last_name
                              ORDER BY min(r.starts_at),g.reservation_group_id LIMIT 500""",
                            (date,date,name,f"%{name}%" if name else None))
                return cur.fetchall()
        rows = self.run_db(query)
        if rows is not None:
            self.clear_tree(self.r_tree)
            for r in rows:
                self.r_tree.insert("", "end", values=(r["reservation_group_id"],r["starts_at"].strftime("%Y-%m-%d %H:%M"),r["ends_at"].strftime("%H:%M"),r["lanes"],r["customer"],r["total_party_size"],r["status"]))
            self.status.set(f"Showing {len(rows)} booking group(s); results are capped at 500.")

    def create_reservation(self):
        try:
            customer = int(self.r_customer.get())
            lane_ids = [int(value.strip()) for value in self.r_lane_ids.get().split(",") if value.strip()]
            party = int(self.r_party.get())
            start = datetime.strptime(self.r_start.get().strip(), "%Y-%m-%d %H:%M")
            end = datetime.strptime(self.r_end.get().strip(), "%Y-%m-%d %H:%M")
            required_lanes = (party + 5) // 6
            if end <= start or not 1 <= party <= 12:
                raise ValueError("End must be after start and party size must be 1-12.")
            if len(lane_ids) != required_lanes or len(set(lane_ids)) != len(lane_ids):
                raise ValueError(f"A party of {party} needs exactly {required_lanes} different lane ID(s).")
            if any(lane_id <= 0 for lane_id in lane_ids):
                raise ValueError("Lane IDs must be positive whole numbers.")
        except ValueError as exc:
            messagebox.showerror("Check booking details", str(exc), parent=self)
            return
        def insert():
            with connect() as conn:
                with conn.transaction():
                    with conn.cursor() as cur:
                        cur.execute("INSERT INTO reservation_groups(customer_id,total_party_size) VALUES (%s,%s) RETURNING reservation_group_id", (customer,party))
                        group_id=cur.fetchone()["reservation_group_id"]
                        remaining=party
                        for lane_id in lane_ids:
                            seats=min(6,remaining)
                            cur.execute("""INSERT INTO reservations(reservation_group_id,customer_id,lane_id,starts_at,ends_at,party_size)
                                          VALUES (%s,%s,%s,%s,%s,%s)""", (group_id,customer,lane_id,start,end,seats))
                            remaining-=seats
                        return group_id
        result = self.run_db(insert)
        if result is not None:
            messagebox.showinfo("Booking created", f"Booking #{result} was created across {len(lane_ids)} lane(s).", parent=self)
            self.search_reservations()
    def build_leagues(self):
        controls = ttk.Frame(self.league_tab)
        controls.pack(fill="x")
        self.team_filter = self.form_row(controls, 0, "Team contains")
        ttk.Button(controls, text="Show roster", command=self.search_roster).grid(row=0, column=2, padx=8)
        ttk.Button(controls, text="Show scoring averages", command=self.search_averages).grid(row=0, column=3, padx=8)
        ttk.Label(self.league_tab, text="Active team rosters and bowler game averages").pack(anchor="w", pady=(8, 0))
        self.league_tree = self.tree(self.league_tab,
            ("league", "season", "day", "team", "bowler", "detail"),
            ("League", "Season", "Meeting day", "Team", "Bowler", "Hand / Scoring"))
        self.search_roster()

    def search_roster(self):
        team = self.team_filter.get().strip() or None
        def query():
            with connect() as conn, conn.cursor() as cur:
                cur.execute("""SELECT lg.league_name,s.season_name,lg.meeting_day,t.team_name,b.bowler_id,c.first_name || ' ' || c.last_name AS bowler,b.handedness
                              FROM team_memberships tm JOIN teams t USING(team_id) JOIN seasons s USING(season_id)
                              JOIN leagues lg USING(league_id) JOIN bowlers b USING(bowler_id) JOIN customers c USING(customer_id)
                              WHERE tm.left_on IS NULL AND (%s::text IS NULL OR t.team_name ILIKE %s)
                              ORDER BY lg.league_name,t.team_name,c.last_name LIMIT 500""", (team, f"%{team}%" if team else None))
                return cur.fetchall()
        rows = self.run_db(query)
        if rows is not None:
            self.clear_tree(self.league_tree)
            for r in rows:
                self.league_tree.insert("", "end", values=(r["league_name"],r["season_name"],r["meeting_day"],r["team_name"],f"{r['bowler']} (ID {r['bowler_id']})",r["handedness"]))
            self.status.set(f"Showing {len(rows)} roster member(s).")

    def search_averages(self):
        name = self.team_filter.get().strip()
        if not name:
            messagebox.showinfo("Bowler name needed", "Enter a bowler last name or part of a name in the search box.", parent=self)
            return
        def query():
            with connect() as conn, conn.cursor() as cur:
                cur.execute("""SELECT b.bowler_id, c.first_name || ' ' || c.last_name AS bowler, COUNT(*) AS games,
                              ROUND(AVG(gs.score),1) AS average, MAX(gs.score) AS high
                              FROM game_scores gs JOIN bowlers b USING(bowler_id) JOIN customers c USING(customer_id)
                              WHERE c.last_name ILIKE %s GROUP BY b.bowler_id,c.first_name,c.last_name ORDER BY average DESC LIMIT 500""", (f"%{name}%",))
                return cur.fetchall()
        rows = self.run_db(query)
        if rows is not None:
            self.clear_tree(self.league_tree)
            for r in rows:
                self.league_tree.insert("", "end", values=("Scoring", "", "", "", f"{r['bowler']} (ID {r['bowler_id']})", f"Avg {r['average']} / {r['games']} games / high {r['high']}"))
            self.status.set(f"Found scoring for {len(rows)} bowler(s).")

    def build_bowler(self):
        panel = ttk.LabelFrame(self.bowler_tab, text="New customer and bowler profile", padding=14)
        panel.pack(anchor="nw", fill="x")
        self.b_first = self.form_row(panel, 0, "First name")
        self.b_last = self.form_row(panel, 1, "Last name")
        self.b_email = self.form_row(panel, 2, "Email")
        self.b_phone = self.form_row(panel, 3, "Phone (optional)")
        self.b_birth = self.form_row(panel, 4, "Birth date YYYY-MM-DD (optional)")
        ttk.Label(panel, text="Handedness").grid(row=5, column=0, sticky="w", padx=(0,8), pady=4)
        self.b_hand = ttk.Combobox(panel, values=("Right", "Left"), state="readonly", width=25)
        self.b_hand.set("Right")
        self.b_hand.grid(row=5, column=1, sticky="ew", pady=4)
        ttk.Button(panel, text="Register bowler", command=self.register_bowler).grid(row=6,column=1,sticky="w",pady=10)
        ttk.Label(self.bowler_tab, text="The customer contact and bowler profile are saved together; if one step fails, neither is kept.", wraplength=800).pack(anchor="w", pady=12)

    def register_bowler(self):
        first, last, email = self.b_first.get().strip(), self.b_last.get().strip(), self.b_email.get().strip()
        if not first or not last or not email:
            messagebox.showerror("Required information", "First name, last name, and email are required.", parent=self)
            return
        phone = self.b_phone.get().strip() or None
        birth = self.b_birth.get().strip() or None
        if birth:
            try:
                datetime.strptime(birth, "%Y-%m-%d")
            except ValueError:
                messagebox.showerror("Invalid date", "Enter birth date as YYYY-MM-DD.", parent=self)
                return
        hand = self.b_hand.get()
        def insert():
            with connect() as conn, conn.transaction(), conn.cursor() as cur:
                cur.execute("INSERT INTO customers(first_name,last_name,email,phone) VALUES (%s,%s,%s,%s) RETURNING customer_id", (first,last,email,phone))
                customer_id=cur.fetchone()["customer_id"]
                cur.execute("INSERT INTO bowlers(customer_id,birth_date,handedness) VALUES (%s,%s,%s) RETURNING bowler_id", (customer_id,birth,hand))
                return cur.fetchone()["bowler_id"]
        result = self.run_db(insert)
        if result is not None:
            messagebox.showinfo("Bowler registered", f"{first} {last} is registered as bowler #{result}.", parent=self)
            for entry in (self.b_first,self.b_last,self.b_email,self.b_phone,self.b_birth): entry.delete(0,"end")
            self.b_hand.set("Right")

    def build_equipment(self):
        bar=ttk.Frame(self.equipment_tab)
        bar.pack(fill="x")
        ttk.Button(bar,text="Refresh inventory",command=self.load_equipment).pack(side="left")
        self.e_tree=self.tree(self.equipment_tab,("id","name","category","quantity","condition"),("ID","Equipment","Category","Quantity","Condition"))
        form=ttk.LabelFrame(self.equipment_tab,text="Update selected item",padding=8)
        form.pack(fill="x",pady=(10,0))
        self.e_quantity=self.form_row(form,0,"New quantity")
        ttk.Label(form,text="Condition").grid(row=1,column=0,sticky="w",padx=(0,8),pady=4)
        self.e_condition=ttk.Combobox(form,values=("Good","Fair","Repair","Retired"),state="readonly",width=25)
        self.e_condition.set("Good")
        self.e_condition.grid(row=1,column=1,sticky="ew",pady=4)
        ttk.Button(form,text="Save update",command=self.update_equipment).grid(row=0,column=2,rowspan=2,padx=10)
        self.e_tree.bind("<<TreeviewSelect>>",self.select_equipment)
        self.load_equipment()

    def load_equipment(self):
        def query():
            with connect() as conn, conn.cursor() as cur:
                cur.execute("SELECT equipment_id,equipment_name,category,quantity,condition FROM equipment ORDER BY equipment_id LIMIT 1000")
                return cur.fetchall()
        rows=self.run_db(query)
        if rows is not None:
            self.clear_tree(self.e_tree)
            for r in rows:self.e_tree.insert("","end",values=(r["equipment_id"],r["equipment_name"],r["category"],r["quantity"],r["condition"]))
            self.status.set(f"Loaded {len(rows)} equipment item(s).")

    def select_equipment(self,event=None):
        selected=self.e_tree.selection()
        if selected:
            vals=self.e_tree.item(selected[0],"values")
            self.e_quantity.delete(0,"end");self.e_quantity.insert(0,vals[3]);self.e_condition.set(vals[4])

    def update_equipment(self):
        selected=self.e_tree.selection()
        if not selected:
            messagebox.showinfo("Select an item","Select an equipment item in the table first.",parent=self);return
        try: quantity=int(self.e_quantity.get())
        except ValueError:
            messagebox.showerror("Invalid quantity","Quantity must be a whole number.",parent=self);return
        if quantity<0:
            messagebox.showerror("Invalid quantity","Quantity cannot be negative.",parent=self);return
        item=int(self.e_tree.item(selected[0],"values")[0]); condition=self.e_condition.get()
        def update():
            with connect() as conn,conn.cursor() as cur:
                cur.execute("UPDATE equipment SET quantity=%s,condition=%s WHERE equipment_id=%s RETURNING equipment_name",(quantity,condition,item))
                return cur.fetchone()
        result=self.run_db(update)
        if result is not None:
            self.status.set(f"Updated {result['equipment_name']}.");self.load_equipment()


def run():
    global DB_CONFIG
    DB_CONFIG = get_database_credentials()
    if DB_CONFIG is None:
        return
    try:
        with connect():
            pass
    except psycopg.Error as exc:
        messagebox.showerror("PostgreSQL connection failed", str(exc))
        return
    app = BowlingCenterGUI()
    app.mainloop()


if __name__ == "__main__":
    run()

