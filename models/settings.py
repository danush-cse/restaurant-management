from models.util import one


def get_settings(db):
    return one(db, "SELECT * FROM restaurant_settings WHERE id = 1")


def update_settings(db, fields):
    db.execute(
        """
        UPDATE restaurant_settings SET
            restaurant_name = ?,
            address = ?,
            phone = ?,
            logo_path = ?,
            upi_id = ?,
            qr_path = ?,
            paper_size = ?,
            currency = ?,
            gst_enabled = ?,
            gst_percent = ?,
            receipt_footer = ?,
            updated_at = ?
        WHERE id = 1
        """,
        (
            fields["restaurant_name"],
            fields["address"],
            fields["phone"],
            fields["logo_path"],
            fields["upi_id"],
            fields["qr_path"],
            fields["paper_size"],
            fields["currency"],
            1 if fields["gst_enabled"] else 0,
            fields["gst_percent"],
            fields["receipt_footer"],
            fields["updated_at"],
        ),
    )
