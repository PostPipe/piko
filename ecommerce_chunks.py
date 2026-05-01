"""
Ecommerce blueprint split into small, focused chunks.
The prompt router selects only the chunks relevant to the user's request,
keeping token output under 400 per chunk while preserving full task context.
"""

ECOMMERCE_CHUNKS = {
    "ecom_overview": {
        "keywords": ["ecommerce", "e-commerce", "shop", "store", "online store", "marketplace", "full system", "complete system"],
        "content": (
            "ECOMMERCE SYSTEM BLUEPRINT\n"
            "System: ecommerce_full_stack\n"
            "Entities: auth(users), categories, products, addresses, cart_items, wishlist_items, orders, order_items, payments, reviews, coupons, notifications.\n"
            "Execution order: auth_preset first, then categories, products, addresses, cart_items, wishlist_items, orders, order_items, payments, reviews, coupons, notifications.\n"
            "All relations use form IDs. Display values separate from stored IDs.\n"
            "Relationship fields marked isRelationalSource=true become globally discoverable.\n"
            "Relational data fields fetch+link from another form. UI shows dropdown, stores ID."
        )
    },
    "ecom_products_categories": {
        "keywords": ["product", "catalog", "category", "categories", "inventory", "stock", "sku"],
        "content": (
            "PRODUCTS FORM: fields: name(text,required,isRelationalSource=true), slug(text), description(textarea), "
            "category(reference to categories form), price(decimal,required), compare_price(decimal), cost_price(decimal), "
            "sku(text), stock_quantity(number), low_stock_threshold(number), weight_kg(decimal), "
            "is_active(checkbox), is_featured(checkbox), images(image_array), tags(text), "
            "rating_avg(decimal), rating_count(number).\n"
            "CATEGORIES FORM: fields: name(text,required,isRelationalSource=true), slug(text), "
            "parent_category(reference to self/categories), image_url(image), sort_order(number).\n"
            "Relation: categories->products (1:N). categories->categories (self-ref via parent)."
        )
    },
    "ecom_cart_wishlist": {
        "keywords": ["cart", "wishlist", "basket", "add to cart", "favorites", "save for later"],
        "content": (
            "CART_ITEMS FORM: fields: user(reference to users), product(reference to products), quantity(number,required), added_at(datetime).\n"
            "WISHLIST_ITEMS FORM: fields: user(reference to users), product(reference to products), added_at(datetime).\n"
            "Rules: cart_items are temporary, user-specific. wishlist does not affect stock.\n"
            "Relations: users->cart_items (1:N), users->wishlist_items (1:N), products->cart_items (1:N), products->wishlist_items (1:N)."
        )
    },
    "ecom_orders": {
        "keywords": ["order", "orders", "checkout", "purchase", "buy", "transaction"],
        "content": (
            "ORDERS FORM: fields: order_number(text,required), user(reference to users), "
            "status(enum:pending,confirmed,processing,shipped,delivered,cancelled,refunded), "
            "address(reference to addresses), subtotal(decimal), discount_amount(decimal), "
            "shipping_amount(decimal), tax_amount(decimal), total_amount(decimal,required), "
            "coupon_code(text), notes(textarea), estimated_delivery_date(datetime).\n"
            "ORDER_ITEMS FORM: fields: order(reference to orders), product(reference to products), "
            "product_name(text/snapshot), product_image(image/snapshot), unit_price(decimal), quantity(number), total_price(decimal).\n"
            "Rules: every order needs at least one order_item. order_items store product snapshot.\n"
            "Relations: users->orders (1:N), orders->order_items (1:N), products->order_items (1:N), addresses->orders (1:N)."
        )
    },
    "ecom_payments": {
        "keywords": ["payment", "payments", "pay", "billing", "invoice", "upi", "card", "gateway"],
        "content": (
            "PAYMENTS FORM: fields: order(reference to orders), user(reference to users), amount(decimal,required), "
            "currency(text), method(enum:upi,card,netbanking,cod,wallet), gateway(text), "
            "gateway_payment_id(text), gateway_order_id(text), status(enum:pending,paid,failed,refunded), paid_at(datetime).\n"
            "Relations: orders->payments (1:N), users->payments (1:N).\n"
            "Order flow: fetch cart -> calculate subtotal -> apply coupon -> create order -> create order_items -> process payment -> reduce stock -> clear cart."
        )
    },
    "ecom_reviews_coupons": {
        "keywords": ["review", "reviews", "rating", "feedback", "coupon", "coupons", "discount", "promo"],
        "content": (
            "REVIEWS FORM: fields: product(reference to products), user(reference to users), order(reference to orders), "
            "rating(number,required), title(text), body(textarea), is_approved(checkbox).\n"
            "COUPONS FORM: fields: code(text,required), type(enum:percent,flat), value(decimal,required), "
            "min_order_value(decimal), max_uses(number), used_count(number), expires_at(datetime).\n"
            "Rules: reviews require a valid order. Coupons have expiry and usage limits.\n"
            "Relations: products->reviews (1:N), users->reviews (removed from user form, linked via reference)."
        )
    },
    "ecom_addresses_notifications": {
        "keywords": ["address", "addresses", "shipping", "delivery", "notification", "notifications", "alert"],
        "content": (
            "ADDRESSES FORM: fields: user(reference to users), label(text), full_name(text,required), phone(text), "
            "line1(text,required), line2(text), city(text,required), state(text), pincode(text,required), country(text), is_default(checkbox).\n"
            "NOTIFICATIONS FORM: fields: user(reference to users), title(text,required), body(textarea), "
            "type(enum:order_update,promo,restock), is_read(checkbox).\n"
            "Relations: users->addresses (1:N), users->notifications (1:N)."
        )
    }
}

def get_all_chunk_keys():
    """Returns all available chunk keys."""
    return list(ECOMMERCE_CHUNKS.keys())

def get_chunk_content(key):
    """Returns the content string for a specific chunk."""
    chunk = ECOMMERCE_CHUNKS.get(key)
    return chunk["content"] if chunk else ""

def get_all_keywords_map():
    """Returns a flat map of keyword -> chunk_key for the router."""
    result = {}
    for key, chunk in ECOMMERCE_CHUNKS.items():
        for kw in chunk["keywords"]:
            result[kw] = key
    return result
