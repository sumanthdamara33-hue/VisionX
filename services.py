import hashlib
import hmac
import io
import os
from datetime import datetime

import qrcode
from flask import current_app
from reportlab.lib.pagesizes import A5
from reportlab.pdfgen import canvas


def make_ticket_pdf(booking, show, movie, theatre, screen):
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A5)
    width, height = A5
    pdf.setFillColorRGB(0.08, 0.08, 0.1)
    pdf.rect(0, 0, width, height, fill=1, stroke=0)
    pdf.setFillColorRGB(0.93, 0.18, 0.23)
    pdf.setFont("Helvetica-Bold", 20)
    pdf.drawString(34, height - 42, "MOVIE MAGIC")
    pdf.setFillColorRGB(1, 1, 1)
    pdf.setFont("Helvetica-Bold", 15)
    pdf.drawString(34, height - 78, movie["title"])
    pdf.setFont("Helvetica", 10)
    lines = [
        f"{theatre['name']}  ·  {screen['name']}",
        f"{show['show_date']} at {show['show_time']}",
        f"Seats: {booking['seat_labels']}",
        f"Booking: {booking['reference']}",
        f"Payment: {booking['payment_status'].upper()}",
        f"Total: Rs. {booking['total_amount'] / 100:.2f}",
    ]
    y = height - 108
    for line in lines:
        pdf.drawString(34, y, line)
        y -= 22
    qr = qrcode.make(booking["reference"])
    qr_buffer = io.BytesIO()
    qr.save(qr_buffer, format="PNG")
    qr_buffer.seek(0)
    from reportlab.lib.utils import ImageReader

    pdf.drawImage(ImageReader(qr_buffer), width - 112, 28, width=78, height=78)
    pdf.setFillColorRGB(0.8, 0.8, 0.8)
    pdf.setFont("Helvetica", 8)
    pdf.drawString(34, 28, "Please arrive 15 minutes before showtime.")
    pdf.save()
    buffer.seek(0)
    return buffer


def make_ticket_qr_png(payload):
    qr = qrcode.make(payload)
    buffer = io.BytesIO()
    qr.save(buffer, format="PNG")
    buffer.seek(0)
    return buffer


def razorpay_client():
    key_id = current_app.config.get("RAZORPAY_KEY_ID")
    key_secret = current_app.config.get("RAZORPAY_KEY_SECRET")
    if not key_id or not key_secret:
        raise RuntimeError("Razorpay test keys are missing. Configure RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET.")
    import razorpay

    return razorpay.Client(auth=(key_id, key_secret))


def verify_razorpay_signature(order_id, payment_id, signature):
    secret = current_app.config["RAZORPAY_KEY_SECRET"]
    body = f"{order_id}|{payment_id}".encode()
    expected = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


def publish_booking_notification(message):
    topic_arn = current_app.config.get("SNS_TOPIC_ARN")
    if not topic_arn:
        return
    import boto3

    client = boto3.client("sns", region_name=current_app.config["AWS_REGION"])
    client.publish(TopicArn=topic_arn, Message=message, Subject="Movie Magic booking")
