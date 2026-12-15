"""Load the Hotel DK (Family Restaurant & Chinese) menu into ONE restaurant.

    python -m app.scripts.seed_dk_menu --email owner@example.com            # add the menu
    python -m app.scripts.seed_dk_menu --email owner@example.com --dry-run  # just show what would be added

The restaurant is found through the owner's login email, so nothing is ever written to any other restaurant.
Safe to run again: items that already exist (same category + name) are skipped, prices are not overwritten.
Two-price items on the printed menu are created as separate "(Half)" / "(Full)" products, so billing stays simple.
Product name = English (for receipts and the kitchen); description = the Marathi name as printed on the menu.
"""
import argparse
from decimal import Decimal

from sqlalchemy import select

from app.core.database import SessionLocal
from app.models import Category, Product, RestaurantMembership, User

H, F = "Half", "Full"

# (category, [(English name, Marathi name, price | {size: price})])
MENU = [
    ("Egg Dishes", [
        ("Anda Masala", "आंडा मसाला", 130), ("Anda Curry", "आंडा करी", 120),
        ("Anda Makhanwala", "आंडा मखनवाला", 160), ("Anda Kolhapuri", "आंडा कोल्हापुरी", 140)]),
    ("Egg Snacks", [
        ("Anda Boil", "आंडा बॉईल", 30), ("Anda Fry", "आंडा फ्राय", 40), ("Anda Half Fry", "आंडा हाफ फ्राय", 60),
        ("Anda Bhurji", "आंडा भुर्जी", 70), ("Anda Omelette", "आंडा ऑम्लेट", 60)]),
    ("Rice", [
        ("Plain Rice", "प्लेन राईस", {H: 60, F: 100}), ("Jeera Rice", "जिरा राईस", {H: 70, F: 110}),
        ("Masala Rice", "मसाला राईस", 170), ("Dal Khichdi", "दाल खिचडी", 200)]),
    ("Biryani", [
        ("Chicken Biryani", "चिकन बिर्याणी", 220), ("Mutton Biryani", "मटण बिर्याणी", 270),
        ("Egg Biryani", "आंडा बिर्याणी", 170), ("Veg Biryani", "व्हेज बिर्याणी", 180)]),
    ("Papad", [
        ("Fry Papad", "फ्राय पापड", 30), ("Roasted Papad", "रोस्टेड पापड", 20), ("Masala Papad", "मसाला पापड", 40)]),
    ("Tandoori Roti", [
        ("Tandoori Roti", "तंदुरी रोटी", 20), ("Butter Roti", "बटर रोटी", 30), ("Naan", "नान", 40),
        ("Butter Naan", "बटर नान", 50), ("Kulcha", "कुलच्या", 30), ("Butter Kulcha", "बटर कुलच्या", 40),
        ("Paratha", "पराठा", 40), ("Butter Paratha", "बटर पराठा", 50), ("Chapati", "चपाती", 20), ("Bhakri", "भाकरी", 20)]),
    ("Veg Dishes", [
        ("Special Veg Handi", "स्पे. व्हेज हंडी", {H: 350, F: 470}), ("Mix Veg", "मिक्स व्हेज", 190),
        ("Veg Kolhapuri", "व्हेज कोल्हापुरी", 200), ("Green Peas Masala", "ग्रीन पिस मसाला", 180),
        ("Paneer Matar Masala", "पनिर मटर मसाला", 220), ("Paneer Masala", "पनिर मसाला", 220),
        ("Paneer Butter Masala", "पनिर बटर मसाला", 220), ("Paneer Tikka Masala", "पनिर टिक्का मसाला", 220),
        ("Kaju Masala", "काजू मसाला", 210), ("Kaju Paneer Masala", "काजू पनिर मसाला", 230), ("Kaju Curry", "काजू करी", 200),
        ("Paneer Kadhai", "पनिर कढई", 220), ("Paneer Bhurji", "पनिर भुर्जी", 250), ("Paneer Kolhapuri", "पनिर कोल्हापुरी", 250),
        ("Shahi Paneer Masala", "शाही पनिर मसाला", 230), ("Dal Fry", "दाल फ्राय", 130), ("Dal Tadka", "दाल तडका", 150),
        ("Dal Kolhapuri", "दाल कोल्हापुरी", 150), ("Akkha Masoor", "आख्खा मसुर", 150)]),
    ("Fish", [
        ("Fish Fry (Katla)", "मच्छी फ्राय - कटला", 150), ("Fish Fry (Rav)", "मच्छी फ्राय - रव", 170),
        ("Fish Plate (Katla)", "मच्छी प्लेट - कटला", 150), ("Fish Plate (Rav)", "मच्छी प्लेट - रव", 170)]),
    ("Kebab", [
        ("Tandoori Chicken", "तंदुरी चिकन", {H: 300, F: 500}), ("Chicken Kebab Tikka", "चिकन कबाब टिक्का", 280),
        ("Paneer Tikka", "पनिर टिक्का", 250)]),
    ("Rassa & Soup", [
        ("Rassa Vati", "रस्सा वाटी", 20), ("Pandhra Rassa Vati", "पांढरा रस्सा वाटी", 20), ("Veg Rassa Vati", "व्हेज रस्सा वाटी", 20),
        ("Rassa Handi", "रस्सा हंडी", {H: 70, F: 130}), ("Pandhra Rassa Handi", "पांढरा रस्सा हंडी", {H: 70, F: 130}),
        ("Veg Rassa Handi", "व्हेज रस्सा हंडी", {H: 70, F: 130}), ("Veg Soup", "व्हेज सुप", 50), ("Chicken Soup", "चिकन सुप", 70)]),
    ("Thali", [
        ("Chicken Thali", "चिकन ताट", 220), ("Mutton Thali", "मटण ताट", 300), ("Egg Masala Thali", "आंडा मसाला ताट", 180),
        ("Egg Curry Thali", "आंडा करी ताट", 170), ("Fish Thali (Rav)", "मच्छी ताट - रव", 300),
        ("Chicken Special Thali", "चिकन स्पेशल ताट", 270), ("Mutton Special Thali", "मटण स्पेशल ताट", 350),
        ("Chicken Kharda Thali", "चिकन खरडा ताट", 250), ("Mutton Kharda Thali", "मटण खरडा ताट", 330)]),
    ("Chinese", [
        ("Gobi Manchurian", "गोबी मंचुरीयन", 180), ("Gobi 65", "गोबी ६५", 140), ("Paneer 65", "पनिर ६५", 180),
        ("Paneer Chilli", "पनिर चिल्ली", 200), ("Paneer Manchurian", "पनिर मंचुरियन", 200),
        ("Mutton Dry", "मटण ड्राय", 230), ("Chicken Dry", "चिकन ड्राय", 150)]),
    ("Non-Veg Starters", [
        ("Chicken 65", "चिकन ६५", 180), ("Chicken Lollipop", "चिकन लॉलीपॉप", {H: 120, F: 200}),
        ("Chicken Chilli", "चिकन चिल्ली", 200), ("Chicken Manchurian", "चिकन मनचुरियन", 200),
        ("Chicken Fried Rice", "चिकन फ्राईड राईस", 170), ("Egg Fried Rice", "आंडा फ्राईड राईस", 170)]),
    ("Non-Veg Chicken", [
        ("Chicken Masala", "चिकन मसाला", 180), ("Chicken Plate", "चिकन प्लेट", 170), ("Chicken Sukka", "चिकन सुक्का", 170),
        ("Chicken Fry", "चिकन फ्राय", 170), ("Chicken Malvani Plate", "चिकन मालवणी प्लेट", 170),
        ("Chicken Kolhapuri", "चिकन कोल्हापुरी", 190), ("Chicken Curry", "चिकन करी", 160),
        ("Chicken Sukka Alani", "चिकन सुक्का आळणी", 150), ("DK Special Chicken Handi", "DK स्पे. चिकन हंडी", {H: 400, F: 700}),
        ("Chicken Malvani", "चिकन मालवणी", {H: 400, F: 750}), ("Chicken Kharda Handi", "चिकन खरडा हंडी", {H: 400, F: 750}),
        ("Chicken Jatra", "चिकन जत्रा", {H: 450, F: 900}), ("Chicken Butter Masala", "चिकन बटर मसाला", {H: 400, F: 800})]),
    ("Non-Veg Mutton", [
        ("Mutton Masala", "मटण मसाला", 240), ("Mutton Sukka", "मटण सुक्का", 240), ("Mutton Fry", "मटण फ्राय", 240),
        ("Mutton Malvani Plate", "मटण मालवणी प्लेट", 250), ("Mutton Kolhapuri", "मटण कोल्हापुरी", 250),
        ("Mutton Curry", "मटण करी", 230), ("Mutton Sukka Alani", "मटण सुक्का आळणी", 240),
        ("DK Special Mutton Handi", "DK स्पे. मटण हंडी", {H: 470, F: 900}), ("Mutton Malvani", "मटण मालवणी", {H: 500, F: 950}),
        ("Mutton Kharda Handi", "मटण खरडा हंडी", {H: 500, F: 950}), ("Jatra Mutton", "जत्रा मटण", {H: 500, F: 1000})]),
]


def rows():
    """Flatten MENU into (category, product name, marathi, price) - one row per sellable product."""
    for cat, items in MENU:
        for en, mr, price in items:
            if isinstance(price, dict):
                for size, p in price.items():
                    yield cat, f"{en} ({size})", mr, p
            else:
                yield cat, en, mr, price


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--email", required=True, help="login email of the Hotel DK owner")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--images", action="store_true", help="also set photos on products that have none (never replaces an existing photo)")
    args = ap.parse_args()
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == args.email.lower().strip()))
        m = user and db.scalar(select(RestaurantMembership).where(RestaurantMembership.user_id == user.id, RestaurantMembership.is_active.is_(True)))
        if not m:
            raise SystemExit(f"No restaurant found for {args.email}")
        rid = m.restaurant_id
        cats = {c.name: c for c in db.scalars(select(Category).where(Category.restaurant_id == rid))}
        added = skipped = 0
        for order, (cat_name, _) in enumerate(MENU, start=1):
            if cat_name not in cats and not args.dry_run:
                cats[cat_name] = Category(restaurant_id=rid, name=cat_name, display_order=order)
                db.add(cats[cat_name])
        db.flush()
        existing = {(p.category_id, p.name) for p in db.scalars(select(Product).where(Product.restaurant_id == rid))}
        for cat_name, name, mr, price in rows():
            cat = cats.get(cat_name)
            if cat and (cat.id, name) in existing:
                skipped += 1
                continue
            added += 1
            if not args.dry_run:
                db.add(Product(restaurant_id=rid, category_id=cat.id, name=name, description=mr, price=Decimal(price)))
        pics = 0
        if args.images:
            from app.scripts.dk_menu_images import IMAGES

            def pic(name):
                base = name.rsplit(" (", 1)[0] if name.endswith((f"({H})", f"({F})")) else name
                return (IMAGES.get(name) or IMAGES.get(base) or (None,))[0]
            for p in db.scalars(select(Product).where(Product.restaurant_id == rid, Product.image_url.is_(None))):
                if url := pic(p.name):
                    pics += 1
                    if not args.dry_run:
                        p.image_url = url
        if args.dry_run:
            db.rollback()
        else:
            db.commit()
        print(f"{'Would add' if args.dry_run else 'Added'} {added} products, skipped {skipped} that already exist ({len(MENU)} categories)." + (f" Photos {'would be ' if args.dry_run else ''}set on {pics} products." if args.images else ""))


if __name__ == "__main__":
    main()
