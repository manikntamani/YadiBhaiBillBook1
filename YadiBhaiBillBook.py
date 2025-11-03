
\"\"\"
Yadi Bhai Pad Band - Digital Bill Book (Desktop)
Single-file Python app using tkinter for GUI, sqlite3 for storage,
Pillow for image generation, requests to fetch logo, pywhatkit to send WhatsApp messages,
apscheduler to schedule reminders.

Features implemented:
- Business header (left: business name + proprietor; right: contacts)
- Customer details: name, mobile, event date (YYYY-MM-DD), address from, address to
- Fuel charge and value (owner/customer)
- Particular requirements (multiline)
- Amounts: total, advance -> balance auto-calculated
- Morning / Night timing option
- Generate bill as PNG (saved to bills/ folder) including logo from URL
- Save bill details into sqlite DB
- Send bill image to customer via WhatsApp (pywhatkit.sendwhats_image)
- Schedule reminders 1 day before event to owner numbers via WhatsApp
- Notes included for usage.
\"\"\"

import os
import sqlite3
import io
import threading
from datetime import datetime, timedelta
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from PIL import Image, ImageDraw, ImageFont, ImageOps
import requests
import pywhatkit
from apscheduler.schedulers.background import BackgroundScheduler

# ---------------------- Configuration ----------------------
BUSINESS_NAME = \"Yadi bhai pad band\"
PROPRIETOR = \"prop: yadi bhai\"
OWNER_NUMBERS = [\"+919912357198\", \"+919398329654\"]  # include country code
LOGO_URL = \"https://i.ibb.co/F1XwWZJ\"  # provided by user
BILLS_DIR = os.path.join(os.getcwd(), \"bills\")
DB_PATH = os.path.join(os.getcwd(), \"bills.db\")
REMINDER_SEND_HOUR = 9  # 9 AM local time for reminders
FONT_PATH = None  # optional: path to a TTF font file for professional fonts

os.makedirs(BILLS_DIR, exist_ok=True)

# ---------------------- Database ----------------------
conn = sqlite3.connect(DB_PATH, check_same_thread=False)
c = conn.cursor()
c.execute('''
CREATE TABLE IF NOT EXISTS bills (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT,
    customer_name TEXT,
    customer_mobile TEXT,
    event_date TEXT,
    address_from TEXT,
    address_to TEXT,
    fuel_charge_owner REAL,
    fuel_charge_customer REAL,
    particulars TEXT,
    timing TEXT,
    total REAL,
    advance REAL,
    balance REAL,
    bill_file TEXT
)
''')
conn.commit()

# ---------------------- Scheduler ----------------------
scheduler = BackgroundScheduler()
scheduler.start()

def schedule_reminder(bill_id, customer_name, event_date_str):
    try:
        event_date = datetime.strptime(event_date_str, \"%Y-%m-%d\")
    except ValueError:
        return
    reminder_time = datetime(event_date.year, event_date.month, event_date.day, REMINDER_SEND_HOUR) - timedelta(days=1)
    if reminder_time <= datetime.now():
        return
    job_id = f\"reminder_{bill_id}\"
    scheduler.add_job(send_reminder_to_owners, 'date', run_date=reminder_time, args=[bill_id], id=job_id)

def send_reminder_to_owners(bill_id):
    # fetch bill details
    cur = conn.cursor()
    cur.execute('SELECT customer_name, event_date, address_from, address_to, timing, total FROM bills WHERE id=?', (bill_id,))
    row = cur.fetchone()
    if not row:
        return
    customer_name, event_date, addr_from, addr_to, timing, total = row
    msg = (f\"Reminder: Upcoming event for {customer_name} on {event_date}\\n\"
           f\"From: {addr_from}\\nTo: {addr_to}\\nTiming: {timing}\\nTotal: {total}\")
    # send message to each owner number
    for num in OWNER_NUMBERS:
        try:
            pywhatkit.sendwhatmsg_instantly(num, msg, wait_time=10, tab_close=True)
        except Exception as e:
            print(\"Reminder send failed to\", num, e)

# ---------------------- Helpers ----------------------

def fetch_logo_image():
    try:
        r = requests.get(LOGO_URL, timeout=10)
        r.raise_for_status()
        return Image.open(io.BytesIO(r.content)).convert('RGBA')
    except Exception as e:
        print('Logo fetch failed:', e)
        return None


def auto_calculate_balance(total_str, advance_str):
    try:
        total = float(total_str) if total_str.strip() != \"\" else 0.0
    except:
        total = 0.0
    try:
        advance = float(advance_str) if advance_str.strip() != \"\" else 0.0
    except:
        advance = 0.0
    balance = total - advance
    return balance

def generate_bill_image(data):
    # Create a clean bill image using PIL
    W, H = 1000, 1400
    bg = Image.new('RGB', (W, H), 'white')
    draw = ImageDraw.Draw(bg)

    # fonts
    try:
        if FONT_PATH and os.path.exists(FONT_PATH):
            h1 = ImageFont.truetype(FONT_PATH, 36)
            h2 = ImageFont.truetype(FONT_PATH, 24)
            small = ImageFont.truetype(FONT_PATH, 18)
        else:
            h1 = ImageFont.truetype(\"arial.ttf\", 36)
            h2 = ImageFont.truetype(\"arial.ttf\", 24)
            small = ImageFont.truetype(\"arial.ttf\", 18)
    except Exception:
        h1 = ImageFont.load_default()
        h2 = ImageFont.load_default()
        small = ImageFont.load_default()

    padding = 30
    # Header
    draw.text((padding, padding), BUSINESS_NAME, font=h1, anchor='la', fill='black')
    draw.text((padding, padding + 40), PROPRIETOR, font=small, anchor='la', fill='black')

    # Contacts right top
    contacts_text = \"Contact: \" + \", \".join(OWNER_NUMBERS)
    tw, th = draw.textsize(contacts_text, font=small)
    draw.text((W - padding - tw, padding), contacts_text, font=small, anchor='la', fill='black')

    # Logo
    logo = fetch_logo_image()
    if logo:
        logo.thumbnail((160, 160))
        bg.paste(logo, (W - padding - 160, padding + 30), logo)

    y = padding + 120
    draw.line([(padding, y), (W - padding, y)], fill='black', width=2)
    y += 20

    # Customer details
    lines = [
        f\"Customer: {data['customer_name']}\",
        f\"Mobile: {data['customer_mobile']}\",
        f\"Event Date: {data['event_date']}\",
        f\"Timing: {data['timing']}\",
        f\"Address From: {data['address_from']}\",
        f\"Address To: {data['address_to']}\",
        f\"Fuel Charge (Owner): {data['fuel_owner']}\",
        f\"Fuel Charge (Customer): {data['fuel_customer']}\",
        f\"Particulars: {data['particulars']}\",
    ]
    for line in lines:
        draw.text((padding, y), line, font=small, anchor='la', fill='black')
        y += 30

    y += 10
    draw.line([(padding, y), (W - padding, y)], fill='black', width=1)
    y += 20

    # Amounts
    draw.text((padding, y), f\"Total: {data['total']}\", font=h2, anchor='la', fill='black')
    y += 40
    draw.text((padding, y), f\"Advance: {data['advance']}\", font=h2, anchor='la', fill='black')
    y += 40
    draw.text((padding, y), f\"Balance: {data['balance']}\", font=h2, anchor='la', fill='black')
    y += 60

    # Footer note
    draw.line([(padding, H-200), (W - padding, H-200)], fill='black', width=1)
    draw.text((padding, H-180), \"Thank you for your business!\", font=small, anchor='la')
    draw.text((padding, H-150), f\"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\", font=small, anchor='la')

    return bg

# ---------------------- GUI ----------------------

class BillBookApp:
    def __init__(self, root):
        self.root = root
        root.title(\"Yadi Bhai Pad Band - Bill Book\")
        root.geometry('900x700')

        frm = ttk.Frame(root, padding=10)
        frm.pack(fill='both', expand=True)

        # Header display
        header = ttk.Frame(frm)
        header.pack(fill='x')
        ttk.Label(header, text=BUSINESS_NAME, font=('Arial', 18, 'bold')).pack(side='left')
        ttk.Label(header, text=PROPRIETOR, font=('Arial', 10)).pack(side='left', padx=(10,0))
        ttk.Label(header, text=\"Contacts: \" + \", \".join(OWNER_NUMBERS)).pack(side='right')

        # Form
        form = ttk.Frame(frm)
        form.pack(fill='both', expand=True, pady=10)

        # Row 1
        ttk.Label(form, text='Customer Name:').grid(row=0, column=0, sticky='w')
        self.customer_name = ttk.Entry(form, width=30)
        self.customer_name.grid(row=0, column=1, sticky='w')

        ttk.Label(form, text='Mobile No:').grid(row=0, column=2, sticky='w')
        self.customer_mobile = ttk.Entry(form, width=20)
        self.customer_mobile.grid(row=0, column=3, sticky='w')

        # Row 2
        ttk.Label(form, text='Event Date (YYYY-MM-DD):').grid(row=1, column=0, sticky='w')
        self.event_date = ttk.Entry(form, width=20)
        self.event_date.grid(row=1, column=1, sticky='w')

        ttk.Label(form, text='Timing:').grid(row=1, column=2, sticky='w')
        self.timing_var = tk.StringVar(value='Morning')
        ttk.Combobox(form, values=['Morning','Night'], textvariable=self.timing_var, width=18).grid(row=1, column=3, sticky='w')

        # Row 3
        ttk.Label(form, text='Address From:').grid(row=2, column=0, sticky='nw')
        self.address_from = tk.Text(form, width=35, height=3)
        self.address_from.grid(row=2, column=1, sticky='w')

        ttk.Label(form, text='Address To:').grid(row=2, column=2, sticky='nw')
        self.address_to = tk.Text(form, width=35, height=3)
        self.address_to.grid(row=2, column=3, sticky='w')

        # Row 4 - Fuel
        ttk.Label(form, text='Fuel Charge (Owner):').grid(row=3, column=0, sticky='w')
        self.fuel_owner = ttk.Entry(form, width=20)
        self.fuel_owner.grid(row=3, column=1, sticky='w')

        ttk.Label(form, text='Fuel Charge (Customer):').grid(row=3, column=2, sticky='w')
        self.fuel_customer = ttk.Entry(form, width=20)
        self.fuel_customer.grid(row=3, column=3, sticky='w')

        # Row 5 - Particulars
        ttk.Label(form, text='Particular Requirements:').grid(row=4, column=0, sticky='nw')
        self.particulars = tk.Text(form, width=70, height=4)
        self.particulars.grid(row=4, column=1, columnspan=3, sticky='w')

        # Row 6 - Amounts
        ttk.Label(form, text='Total:').grid(row=5, column=0, sticky='w')
        self.total_entry = ttk.Entry(form, width=20)
        self.total_entry.grid(row=5, column=1, sticky='w')
        self.total_entry.bind('<KeyRelease>', self._recalc)

        ttk.Label(form, text='Advance:').grid(row=5, column=2, sticky='w')
        self.advance_entry = ttk.Entry(form, width=20)
        self.advance_entry.grid(row=5, column=3, sticky='w')
        self.advance_entry.bind('<KeyRelease>', self._recalc)

        ttk.Label(form, text='Balance:').grid(row=6, column=0, sticky='w')
        self.balance_var = tk.StringVar(value='0.0')
        ttk.Label(form, textvariable=self.balance_var).grid(row=6, column=1, sticky='w')

        # Buttons
        btn_frm = ttk.Frame(frm)
        btn_frm.pack(fill='x', pady=10)
        ttk.Button(btn_frm, text='Save Bill', command=self.save_bill).pack(side='left', padx=5)
        ttk.Button(btn_frm, text='Generate & Save Bill Image', command=self.generate_and_save).pack(side='left', padx=5)
        ttk.Button(btn_frm, text='Send Bill to Customer (WhatsApp)', command=self.send_bill_to_customer).pack(side='left', padx=5)
        ttk.Button(btn_frm, text='Start Reminder Scheduler', command=self.start_scheduler_job).pack(side='left', padx=5)
        ttk.Button(btn_frm, text='Send Test Reminder Now', command=self.test_reminder_now).pack(side='left', padx=5)

        # Load existing bills and schedule reminders for future events
        self.load_and_schedule_existing()

    def _recalc(self, event=None):
        total = self.total_entry.get()
        advance = self.advance_entry.get()
        bal = auto_calculate_balance(total, advance)
        self.balance_var.set(str(bal))

    def collect_data(self):
        data = {
            'customer_name': self.customer_name.get().strip(),
            'customer_mobile': self.customer_mobile.get().strip(),
            'event_date': self.event_date.get().strip(),
            'address_from': self.address_from.get('1.0', 'end').strip(),
            'address_to': self.address_to.get('1.0', 'end').strip(),
            'fuel_owner': self.fuel_owner.get().strip(),
            'fuel_customer': self.fuel_customer.get().strip(),
            'particulars': self.particulars.get('1.0', 'end').strip(),
            'timing': self.timing_var.get(),
            'total': float(self.total_entry.get()) if self.total_entry.get().strip()!='' else 0.0,
            'advance': float(self.advance_entry.get()) if self.advance_entry.get().strip()!='' else 0.0,
        }
        data['balance'] = data['total'] - data['advance']
        return data

    def save_bill(self):
        data = self.collect_data()
        # validate
        if not data['customer_name'] or not data['customer_mobile'] or not data['event_date']:
            messagebox.showwarning('Validation', 'Customer name, mobile and event date are required')
            return
        timestamp = datetime.now().isoformat()
        # generate bill image and save
        img = generate_bill_image(data)
        filename = f\"bill_{data['customer_name'].replace(' ','_')}_{datetime.now().strftime('%Y%m%d%H%M%S')}.png\"
        path = os.path.join(BILLS_DIR, filename)
        img.save(path)

        cur = conn.cursor()
        cur.execute('''INSERT INTO bills (timestamp, customer_name, customer_mobile, event_date, address_from, address_to, fuel_charge_owner, fuel_charge_customer, particulars, timing, total, advance, balance, bill_file)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)''', (
            timestamp, data['customer_name'], data['customer_mobile'], data['event_date'], data['address_from'], data['address_to'],
            float(data['fuel_owner']) if data['fuel_owner'] else 0.0, float(data['fuel_customer']) if data['fuel_customer'] else 0.0,
            data['particulars'], data['timing'], data['total'], data['advance'], data['balance'], path
        ))
        conn.commit()
        bill_id = cur.lastrowid
        schedule_reminder(bill_id, data['customer_name'], data['event_date'])
        messagebox.showinfo('Saved', f'Bill saved to {path} and scheduled reminder (if applicable).')

    def generate_and_save(self):
        data = self.collect_data()
        if not data['customer_name']:
            messagebox.showwarning('Validation', 'Enter customer name')
            return
        img = generate_bill_image(data)
        filename = filedialog.asksaveasfilename(defaultextension='.png', initialdir=BILLS_DIR,
                                                filetypes=[('PNG Image','*.png')],
                                                initialfile=f\"bill_{data['customer_name'].replace(' ','_')}.png\")
        if filename:
            img.save(filename)
            messagebox.showinfo('Saved', f'Bill image saved to {filename}')

    def send_bill_to_customer(self):
        data = self.collect_data()
        if not data['customer_mobile']:
            messagebox.showwarning('Validation', 'Enter customer mobile number (with country code, e.g. +91...)')
            return
        # generate temporary image
        img = generate_bill_image(data)
        temp_path = os.path.join(BILLS_DIR, f\"temp_send_{datetime.now().strftime('%Y%m%d%H%M%S')}.png\")
        img.save(temp_path)
        msg = f\"Hello {data['customer_name']}, here is your bill for event on {data['event_date']}. Total: {data['total']}, Balance: {data['balance']}\"
        # sending in separate thread to avoid blocking UI
        threading.Thread(target=self._send_whatsapp_image, args=(data['customer_mobile'], temp_path, msg)).start()

    def _send_whatsapp_image(self, number, image_path, caption):
        try:
            # pywhatkit has sendwhats_image function: (phone_no, img_path, caption)
            pywhatkit.sendwhats_image(number, image_path, caption=caption, wait_time=10, tab_close=True)
            messagebox.showinfo('Sent', f'Bill image sent to {number}.')
        except Exception as e:
            messagebox.showerror('Send Failed', f'Could not send WhatsApp message: {e}')

    def start_scheduler_job(self):
        messagebox.showinfo('Scheduler', 'Scheduler is started in background. Keep the app running for reminders to be delivered.')

    def test_reminder_now(self):
        # Insert a quick test reminder to owners for the currently filled customer
        data = self.collect_data()
        # temp insert into db
        cur = conn.cursor()
        timestamp = datetime.now().isoformat()
        cur.execute('''INSERT INTO bills (timestamp, customer_name, customer_mobile, event_date, address_from, address_to, fuel_charge_owner, fuel_charge_customer, particulars, timing, total, advance, balance, bill_file)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)''', (
            timestamp, data['customer_name'] or 'TestUser', data['customer_mobile'] or '+919000000000', data['event_date'] or datetime.now().strftime('%Y-%m-%d'), data['address_from'], data['address_to'],
            float(data['fuel_owner']) if data['fuel_owner'] else 0.0, float(data['fuel_customer']) if data['fuel_customer'] else 0.0,
            data['particulars'], data['timing'], data['total'], data['advance'], data['balance'], ''
        ))
        conn.commit()
        bill_id = cur.lastrowid
        # send reminder immediately
        threading.Thread(target=send_reminder_to_owners, args=(bill_id,)).start()
        messagebox.showinfo('Test', 'Test reminder sent to owner numbers (WhatsApp Web will open).')

    def load_and_schedule_existing(self):
        cur = conn.cursor()
        cur.execute('SELECT id, event_date, customer_name FROM bills')
        rows = cur.fetchall()
        for r in rows:
            bill_id, event_date, cname = r
            try:
                schedule_reminder(bill_id, cname, event_date)
            except Exception as e:
                print('Could not schedule for', bill_id, e)


if __name__ == '__main__':
    root = tk.Tk()
    app = BillBookApp(root)
    root.mainloop()
