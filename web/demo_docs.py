"""Make the "ready to file" demo documents for the moving-house flow and upload them to the documents bucket.

The kit's own samples (samples/*.pdf) are dated early 2026, so today they are all expired. That is a good demo of the agent
catching problems, but it can never reach "ready". These documents are dated relative to today so the happy path works:

    cd web && uv run --with fpdf2 python demo_docs.py

Re-run it whenever the dates drift (the lease and the insurance run for about a year; the license is set to expire in 20 days,
which is inside the 30-day renewal window). Everything here is synthetic.
"""
import io
from datetime import date, timedelta

import boto3

REGION = "us-west-2"
PREFIX = "samples/demo-ready/"      # "samples/" is the prefix the agent treats as demonstration documents


def d(x):
    return x.strftime("%d %B %Y")


def build(title, rows):
    from fpdf import FPDF
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 18)
    pdf.cell(0, 12, title, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "I", 10)
    pdf.cell(0, 8, "SYNTHETIC DEMONSTRATION DOCUMENT - NOT A REAL RECORD", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    pdf.set_font("Helvetica", "", 13)
    for k, v in rows:
        pdf.cell(60, 10, f"{k}:")
        pdf.cell(0, 10, v, new_x="LMARGIN", new_y="NEXT")
    out = pdf.output()
    return bytes(out)


def documents(today):
    return {
        "lease-contract.pdf": ("Residential Lease Contract", [
            ("Reference No", "LC-2026-DEMO01"), ("Tenant", "Demo Resident"), ("Landlord", "Marina Properties Co."),
            ("Property Address", "Apartment 5A, Marina Walk 12, Dubai"), ("Lease Term", "12 months"),
            ("Start Date", d(today - timedelta(days=10))), ("End Date", d(today + timedelta(days=355))), ("Monthly Rent", "5500")]),
        "business-license.pdf": ("Business License", [
            ("Reference No", "BL-2025-DEMO02"), ("License Holder", "Demo Resident"), ("Business Name", "Demo Bakery LLC"),
            ("License Type", "Commercial - Food Service"), ("Issuing Department", "Department of Commerce"),
            ("Registered Address", "Unit 3, Marina Plaza, Dubai"), ("Issue Date", d(today - timedelta(days=345))),
            ("Expiry Date", d(today + timedelta(days=20))), ("Status", "Active - eligible for renewal within 30 days of expiry")]),
        "tax-clearance-certificate.pdf": ("Tax Clearance Certificate", [
            ("Reference No", "TCC-2026-DEMO03"), ("Issued To", "Demo Bakery LLC"), ("Issuing Authority", "General Tax Authority"),
            ("Issue Date", d(today - timedelta(days=10))), ("Valid Until", d(today + timedelta(days=355))),
            ("Status", "Cleared - no outstanding liabilities"), ("Outstanding Balance", "0.00")]),
        "vehicle-title.pdf": ("Vehicle Title", [
            ("Reference No", "VT-2021-DEMO04"), ("Owner", "Demo Resident"), ("Vehicle Make/Model", "Toyota Corolla"),
            ("Model Year", "2021"), ("Plate Number", "DXB 4821"), ("Registration Date", "05 May 2021"),
            ("Registered Address", "Unit 3, Marina Plaza, Dubai")]),
        "insurance-certificate.pdf": ("Motor Insurance Certificate", [
            ("Reference No", "INS-2026-DEMO05"), ("Policy Holder", "Demo Resident"), ("Insurer", "United Gulf Insurance"),
            ("Insured Vehicle", "Toyota Corolla 2021, Plate DXB 4821"), ("Coverage Type", "Comprehensive"), ("Status", "Valid"),
            ("Effective Date", d(today - timedelta(days=10))), ("Expiry Date", d(today + timedelta(days=355)))]),
    }


if __name__ == "__main__":
    ssm = boto3.client("ssm", region_name=REGION)
    bucket = ssm.get_parameter(Name="/app/workshop/govease/documents-bucket")["Parameter"]["Value"]
    s3 = boto3.client("s3", region_name=REGION)
    for name, (title, rows) in documents(date.today()).items():
        s3.put_object(Bucket=bucket, Key=PREFIX + name, Body=build(title, rows), ServerSideEncryption="AES256", ContentType="application/pdf")
        print("uploaded", PREFIX + name)
