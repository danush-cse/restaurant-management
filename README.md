# Restaurant Billing and Management

A mobile-first billing app for a small restaurant in India. The owner can run the day from a phone: take bills, record cash and UPI, print receipts, manage the menu, and read sales reports.

Sample dishes are added the first time the database is created. They are menu items only. The app does not create sample bills or sample payments.

## What you need

- Windows 10 or 11
- Python 3.11 or newer

Check Python from Command Prompt or PowerShell:

```bat
python --version
```

## Install and run

Open a terminal in this folder (`D:\restaurant-management`).

```bat
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000) on this computer.

Sign in with one of these accounts:

- Admin: username `owner`, password `owner123`
- Staff: username `staff`, password `staff123`

The admin can change menu prices, restaurant settings, reports, and bill cancellations. Staff can take bills, confirm cash and UPI, reprint receipts, and change their own password. Change both passwords from Settings after the first login.

The database file is `instance\restaurant.db`. It stays on disk when you stop and start the app. Uploaded photos are stored in `static\uploads`.

## Use it from a phone

1. Connect the phone and the computer to the same Wi-Fi network.
2. Find the computer's IPv4 address with `ipconfig`.
3. On the phone, open `http://<computer-ip>:5000`.
4. If the page does not load, allow Python through Windows Firewall for private networks.

The billing screen uses large buttons, a bottom menu on phones, and a sidebar on a computer.

## Daily billing

1. Open **New bill**.
2. Tap dishes, then adjust quantities.
3. Choose cash or UPI.
4. For cash, enter the amount received. The screen shows the change.
5. For UPI, show the QR code. The customer pays the exact amount in Google Pay, PhonePe, Paytm, or another UPI app.
6. Tap the confirmation button only after the money has arrived. A QR code alone does not mark the bill paid.
7. Print the receipt. In the print dialog, pick the 58mm, 80mm, or A4 printer and choose the paper size saved in Settings.

Pending UPI bills are listed under **Payments**. They are not included in sales until you confirm them. Cancelled bills stay in history and are removed from sales totals.

## Settings

Settings stores the restaurant name, address, phone, logo, UPI ID, optional QR image, paper size (58mm, 80mm, or A4), INR currency, GST percent, and the receipt footer. Old bills keep the prices, tax, and item names from the moment they were saved.

Replace `restaurant@upi` with the restaurant's real UPI ID before taking UPI payments.

## Tests

With the virtual environment active:

```bat
python -m pytest
```
