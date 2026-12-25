"""
Fake business data for the concept demos: "SunPoa Solar", a small solar shop in Nairobi.

There are TWO kinds of business data here, and they are used differently:

  1. PRODUCTS  = STRUCTURED data (rows with fixed fields: name, price, stock).
                 Best answered by a normal TOOL that looks up exact values.
                 (Like check_switch_status: exact facts, no searching needed.)

  2. KNOWLEDGE = UNSTRUCTURED data (free text: policies, FAQs, how-tos).
                 Too big to send every time, so we SEARCH it and send only the
                 relevant passages. That search-then-answer pattern is RAG.

In a real business, PRODUCTS would be a database table and KNOWLEDGE would be
hundreds of documents (PDFs, web pages, support notes).
"""

# ---------------------------------------------------------------------
# 1. STRUCTURED: the product catalogue (prices in KES)
# ---------------------------------------------------------------------
PRODUCTS = {
    "P100": {"name": "SunPoa 100W Solar Panel", "price_kes": 8500, "in_stock": 24},
    "P200": {"name": "SunPoa 200W Solar Panel", "price_kes": 15500, "in_stock": 9},
    "B50":  {"name": "50Ah Lithium Battery", "price_kes": 18500, "in_stock": 0},
    "B100": {"name": "100Ah Lithium Battery", "price_kes": 32000, "in_stock": 5},
    "K1":   {"name": "Home Starter Kit (100W panel, 50Ah battery, 4 bulbs)", "price_kes": 29900, "in_stock": 12},
    "L1":   {"name": "Solar Study Lamp", "price_kes": 1200, "in_stock": 150},
}

# ---------------------------------------------------------------------
# 2. UNSTRUCTURED: the knowledge base, already split into "chunks".
# Each chunk has an id (so answers can CITE their source) and some text.
# Splitting long documents into small chunks is the first step of any RAG system:
# we retrieve chunks, not whole documents, to keep the context small and focused.
# ---------------------------------------------------------------------
KNOWLEDGE = [
    {"id": "delivery-1", "title": "Delivery in Nairobi",
     "text": "Delivery within Nairobi is free for orders above KES 10,000 and takes 1 to 2 working days. "
             "Orders below KES 10,000 pay a flat delivery fee of KES 300."},
    {"id": "delivery-2", "title": "Delivery outside Nairobi",
     "text": "We deliver countrywide through G4S and Wells Fargo courier. Delivery outside Nairobi "
             "costs KES 800 and takes 3 to 5 working days. You get an SMS with a tracking number."},
    {"id": "returns-1", "title": "Returns policy",
     "text": "You can return any unused product in its original packaging within 7 days of delivery "
             "for a full refund. Refunds are sent to your M-PESA within 3 working days after we receive the item."},
    {"id": "warranty-1", "title": "Warranty",
     "text": "Solar panels have a 10-year performance warranty. Lithium batteries have a 3-year warranty. "
             "Lamps and bulbs have a 1-year warranty. Keep your receipt or order number to make a claim."},
    {"id": "payment-1", "title": "Payment options",
     "text": "We accept M-PESA (Paybill 400200, account = your order number), Visa and Mastercard. "
             "Lipa Mdogo Mdogo: the Home Starter Kit can be paid in instalments of KES 100 per day."},
    {"id": "install-1", "title": "Installation",
     "text": "Professional installation is available in Nairobi, Kiambu and Machakos for KES 2,500 per visit. "
             "A technician calls you within 24 hours of purchase to book a time."},
    {"id": "hours-1", "title": "Opening hours and contacts",
     "text": "Our shop on Moi Avenue is open Monday to Saturday, 8am to 6pm. Closed on Sundays and public holidays. "
             "Call or WhatsApp 0700 000 000 to talk to a person."},
    {"id": "battery-care-1", "title": "Battery care tips",
     "text": "To make a lithium battery last longer, avoid draining it below 20 percent, keep it in a cool dry place "
             "and out of direct sun. A healthy battery lasts 2,000 or more charge cycles."},
]
