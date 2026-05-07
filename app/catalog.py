import re
import zipfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path


WORKBOOK_NAME = "api_catalog_20260505_000307.xlsx"
SUPPORTED_TOPUP_SHEETS = {
    "TopUp",
}
TRAVEL_ESIM_SHEET = "Travel eSIM"
TRAVEL_ESIM_ID_SHEET = "Travel eSIM IDs"
TRAVEL_ESIM_IMAGE = "travelEsim.png"
XML_NS = {
    "main": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
}


@dataclass(frozen=True)
class CatalogProduct:
    sku: str
    title: str
    carrier: str
    source_sheet: str
    amount_text: str
    fee_text: str = ""
    bucket: str = ""
    min_amount: float | None = None
    max_amount: float | None = None
    fixed_amount: float | None = None

    @property
    def is_variable_amount(self):
        return self.min_amount is not None and self.max_amount is not None and self.min_amount != self.max_amount

    @property
    def display_label(self):
        amount_piece = self.amount_text or "Amount unavailable"
        return f"{self.carrier} | {self.title} | SKU {self.sku} | {amount_piece}"


@dataclass(frozen=True)
class TravelEsimPlan:
    client_sku: str
    plan_id: str
    title: str
    country: str
    display_country: str
    iso2: str
    iso2_primary: str
    included_countries: str
    searchable_countries: str
    searchable_iso2: str
    dealer_price_text: str
    data_gb_text: str
    days_text: str
    validity_label: str
    dealer_price: float | None
    data_gb: float | None
    validity_days: int | None
    is_regional_global: bool = False
    provider_name: str = "yesim"

    @property
    def display_label(self):
        pieces = [self.display_country, self.title]
        if self.data_gb_text:
            pieces.append(f"{self.data_gb_text} GB")
        if self.days_text:
            pieces.append(f"{self.days_text} days")
        if self.dealer_price_text:
            pieces.append(self.dealer_price_text)
        return " | ".join(pieces)

    @property
    def card_subtitle(self):
        subtitle_parts = []
        if self.data_gb_text:
            subtitle_parts.append(f"{self.data_gb_text} GB")
        if self.days_text:
            subtitle_parts.append(f"{self.days_text} days")
        if self.dealer_price_text:
            subtitle_parts.append(self.dealer_price_text)
        return " • ".join(subtitle_parts)


IMAGE_ALIASES = {
    "gen mobile": "Genmobile.png",
    "genmobile": "Genmobile.png",
    "mobile x": "MobileX.jpg",
    "mobilex domestic": "MobileX.jpg",
    "mobilex travel": "MobileX.jpg",
    "linkup": "Linkup.png",
    "linkup mobile": "Linkup.png",
    "t-mobile": "T-mobile RTR.jpg",
    "t mobile": "T-mobile RTR.jpg",
    "t-mobile rtr": "T-mobile RTR.jpg",
    "tmobile": "T-mobile RTR.jpg",
    "at&t": "AT&T RTR.jpg",
    "at&t rtr": "AT&T RTR.jpg",
    "at&t mexico rtr": "AT&T RTR.jpg",
    "att mexico rtr": "AT&T RTR.jpg",
    "att": "AT&T RTR.jpg",
    "boost mobile rtr": "Boost RTR.jpg",
    "boost": "Boost RTR.jpg",
    "bait rtr": "Domestic Topups.png",
    "claro": "Claro RTR.png",
    "claro rtr": "Claro RTR.png",
    "cricket": "Cricket RTR.jpg",
    "cricket rtr": "Cricket RTR.jpg",
    "cubacel": "Cubacel RTR.png",
    "cubacel rtr": "Cubacel RTR.png",
    "digicel": "Digicel RTR.png",
    "digicel rtr": "Digicel RTR.png",
    "flow": "Flow RTR.png",
    "flow rtr": "Flow RTR.png",
    "h2o": "H2O RTR.jpg",
    "h2o rtr": "H2O RTR.jpg",
    "h2o wireless rtr": "H2O RTR.jpg",
    "metro": "Metro RTR.png",
    "metropcs": "Metro RTR.png",
    "metropcs rtr": "Metro RTR.png",
    "movistar": "Movistar RTR.webp",
    "movistar rtr": "Movistar RTR.webp",
    "movistar bundle rtr": "Movistar RTR.webp",
    "movistar fx rtr": "Movistar RTR.webp",
    "nauta": "Nauta RTR.png",
    "nauta rtr": "Nauta RTR.png",
    "net10": "Net10 RTR.jpg",
    "net 10": "Net10 RTR.jpg",
    "net 10 rtr": "Net10 RTR.jpg",
    "orange": "Orange RTR.png",
    "orange rtr": "Orange RTR.png",
    "pageplus": "PagePlus RTR.jpg",
    "page plus": "PagePlus RTR.jpg",
    "page plus rtr": "PagePlus RTR.jpg",
    "simple mobile": "Simple Mobile RTR.jpg",
    "simple mobile rtr": "Simple Mobile RTR.jpg",
    "simple mobile rtr family": "Simple Mobile RTR.jpg",
    "straight talk": "Straight Talk RTR.jpg",
    "straight talk rtr": "Straight Talk RTR.jpg",
    "telecel": "Telecel RTR.png",
    "telcel": "Telecel RTR.png",
    "telcel rtr": "Telecel RTR.png",
    "telcel usd rtr": "Telecel RTR.png",
    "telenor": "Telenor RTR.jpg",
    "telenor rtr": "Telenor RTR.jpg",
    "tigo": "Tigo RTR.png",
    "tigo rtr": "Tigo RTR.png",
    "total by verizon": "total-by-verizon.png",
    "total by verizon rtr": "total-by-verizon.png",
    "ufone": "Ufone RTR.jpg",
    "ufone rtr": "Ufone RTR.jpg",
    "ultra mobile": "Ultra-mobile.png",
    "ultra mobile rtr": "Ultra-mobile.png",
    "us cellular": "US Cellular RTR.jpg",
    "us cellular rtr": "US Cellular RTR.jpg",
    "verizon": "Verizon RTR.jpg",
    "verizon rtr": "Verizon RTR.jpg",
    "viva": "Viva RTR.png",
    "viva rtr": "Viva RTR.png",
    "warid": "Warid RTR.jpg",
    "warid rtr": "Warid RTR.jpg",
    "zong": "Zong RTR.jpg",
    "zong rtr": "Zong RTR.jpg",
    "domestic": "Domestic Topups.png",
}


def workbook_path():
    return Path(__file__).resolve().parent.parent / WORKBOOK_NAME


@lru_cache(maxsize=1)
def load_topup_catalog():
    path = workbook_path()
    if not path.exists():
        return []

    with zipfile.ZipFile(path) as archive:
        shared_strings = _shared_strings(archive)
        sheets = _sheet_map(archive)
        products = []
        for sheet_name, sheet_target in sheets:
            if sheet_name not in SUPPORTED_TOPUP_SHEETS or not sheet_target:
                continue
            products.extend(_products_from_sheet(archive, shared_strings, sheet_name, sheet_target))
        return products


@lru_cache(maxsize=1)
def load_travel_esim_catalog():
    path = workbook_path()
    if not path.exists():
        return []

    with zipfile.ZipFile(path) as archive:
        shared_strings = _shared_strings(archive)
        sheet_targets = dict(_sheet_map(archive))
        plan_sheet_target = sheet_targets.get(TRAVEL_ESIM_SHEET)
        id_sheet_target = sheet_targets.get(TRAVEL_ESIM_ID_SHEET)
        if not plan_sheet_target:
            return []

        plan_rows = _sheet_records(archive, shared_strings, plan_sheet_target)
        id_rows = _sheet_records(archive, shared_strings, id_sheet_target) if id_sheet_target else []
        ids_by_plan = {}
        ids_by_name = {}
        for row in id_rows:
            plan_id = (row.get("Plan ID") or "").strip()
            name = (row.get("Name") or "").strip()
            if plan_id:
                ids_by_plan[plan_id] = row
            if name:
                ids_by_name[name] = row

        plans = []
        for row in plan_rows:
            plan_id = (row.get("ID") or "").strip()
            raw_title = (row.get("Name") or "").strip()
            id_row = ids_by_plan.get(plan_id) or ids_by_name.get(raw_title) or {}
            client_sku = (id_row.get("Client SKU") or "").strip()
            included_countries = (row.get("Included Countries") or id_row.get("Country") or raw_title).strip()
            iso2 = (row.get("ISO2") or "").strip()
            dealer_price_text = _normalize_currency(id_row.get("Dealer Price") or row.get("Partner Price") or "")
            data_gb_text = _clean_number_text(row.get("Data, GB") or "")
            days_text = _clean_number_text(row.get("days") or "")
            countries_list = _split_multi_value(included_countries)
            iso2_list = _split_multi_value(iso2)
            display_country = countries_list[0] if countries_list else included_countries or "Travel eSIM"
            iso2_primary = iso2_list[0] if iso2_list else ""
            is_regional_global = len(countries_list) > 1 or len(iso2_list) > 1 or "global" in raw_title.lower()
            title = _format_esim_title(raw_title, display_country, data_gb_text, days_text)

            if not plan_id:
                continue

            plans.append(
                TravelEsimPlan(
                    client_sku=client_sku or f"yesim:{plan_id}",
                    plan_id=plan_id,
                    title=title or plan_id,
                    country=included_countries or "Travel eSIM",
                    display_country=display_country,
                    iso2=iso2,
                    iso2_primary=iso2_primary,
                    included_countries=included_countries or "",
                    searchable_countries=" ".join(countries_list).lower(),
                    searchable_iso2=" ".join(iso2_list).lower(),
                    dealer_price_text=dealer_price_text,
                    data_gb_text=data_gb_text,
                    days_text=days_text,
                    validity_label=_validity_label(days_text),
                    dealer_price=_safe_float(dealer_price_text),
                    data_gb=_safe_float(data_gb_text),
                    validity_days=_safe_int(days_text),
                    is_regional_global=is_regional_global,
                )
            )

        return sorted(plans, key=lambda item: (item.display_country.lower(), item.is_regional_global, item.dealer_price or 0, item.data_gb or 0, item.title.lower()))


def get_topup_product(sku):
    for product in load_topup_catalog():
        if product.sku == sku:
            return product
    return None


def get_travel_esim_plan(plan_id):
    for plan in load_travel_esim_catalog():
        if plan.plan_id == plan_id:
            return plan
    return None


def group_topup_products():
    grouped_by_bucket = {
        "domestic": [],
        "international": [],
    }

    raw_groups = {}
    for product in load_topup_catalog():
        bucket_key = "domestic" if (product.bucket or "").strip().upper() == "DOMESTIC" else "international"
        raw_groups.setdefault(bucket_key, {})
        raw_groups[bucket_key].setdefault(product.carrier, []).append(product)

    for bucket_key, carrier_map in raw_groups.items():
        for carrier, products in sorted(carrier_map.items()):
            grouped_by_bucket[bucket_key].append(
                {
                    "carrier": carrier,
                    "image": _carrier_image_filename(carrier),
                    "product_count": len(products),
                    "products": sorted(products, key=lambda item: (item.title.lower(), item.sku)),
                }
            )

    return grouped_by_bucket


def group_travel_esim_plans():
    grouped = {}
    for plan in load_travel_esim_catalog():
        grouped.setdefault(plan.country, []).append(plan)

    groups = []
    for country, plans in sorted(grouped.items()):
        ordered_plans = sorted(plans, key=lambda item: (item.dealer_price or 0, item.data_gb or 0, item.validity_days or 0))
        groups.append(
            {
                "country": country,
                "image": TRAVEL_ESIM_IMAGE,
                "iso2": ordered_plans[0].iso2_primary if ordered_plans else "",
                "starting_price": ordered_plans[0].dealer_price_text if ordered_plans and ordered_plans[0].dealer_price_text else "",
                "plans": ordered_plans,
            }
        )
    return groups


def _shared_strings(archive):
    if "xl/sharedStrings.xml" not in archive.namelist():
        return []
    root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
    values = []
    for item in root.findall("main:si", XML_NS):
        values.append("".join(node.text or "" for node in item.iterfind(".//main:t", XML_NS)))
    return values


def _sheet_map(archive):
    workbook = ET.fromstring(archive.read("xl/workbook.xml"))
    rels = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
    rel_targets = {}
    for rel in rels:
        rel_id = rel.attrib.get("Id")
        target = rel.attrib.get("Target")
        if rel_id and target:
            rel_targets[rel_id] = f"xl/{target}"

    sheets = []
    for sheet in workbook.find("main:sheets", XML_NS):
        rel_id = sheet.attrib.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
        sheets.append((sheet.attrib.get("name", ""), rel_targets.get(rel_id)))
    return sheets


def _products_from_sheet(archive, shared_strings, sheet_name, sheet_target):
    rows = _sheet_records(archive, shared_strings, sheet_target)
    products = []
    for record in rows:
        product = _normalize_product(sheet_name, record)
        if product:
            products.append(product)
    return products


def _sheet_records(archive, shared_strings, sheet_target):
    root = ET.fromstring(archive.read(sheet_target))
    rows = root.findall(".//main:sheetData/main:row", XML_NS)
    if not rows:
        return []

    header_map = _row_dict(rows[0], shared_strings)
    records = []
    for row in rows[1:]:
        record = _row_dict(row, shared_strings)
        if not record:
            continue
        records.append({column_name: record.get(column_ref, "").strip() for column_ref, column_name in header_map.items()})
    return records


def _row_dict(row, shared_strings):
    values = {}
    for cell in row.findall("main:c", XML_NS):
        ref = cell.attrib.get("r", "")
        col = "".join(ch for ch in ref if ch.isalpha())
        if not col:
            continue
        values[col] = _cell_value(cell, shared_strings)
    return values


def _cell_value(cell, shared_strings):
    cell_type = cell.attrib.get("t")
    if cell_type == "inlineStr":
        inline = cell.find("main:is", XML_NS)
        return "".join(node.text or "" for node in inline.iterfind(".//main:t", XML_NS)) if inline is not None else ""

    value_node = cell.find("main:v", XML_NS)
    if value_node is None or value_node.text is None:
        return ""
    raw = value_node.text
    if cell_type == "s" and raw.isdigit():
        return shared_strings[int(raw)]
    return raw


def _normalize_product(sheet_name, header_lookup):
    sku = header_lookup.get("Client SKU") or header_lookup.get("SKU")
    if not sku:
        return None

    title = (
        header_lookup.get("Description")
        or header_lookup.get("Name")
        or header_lookup.get("Product Title")
        or sku
    )
    carrier = header_lookup.get("Carrier") or sheet_name
    amount_text = header_lookup.get("Amount", "")
    fee_text = header_lookup.get("Fee", "")
    bucket = header_lookup.get("Bucket", "")
    min_amount, max_amount, fixed_amount = _parse_amounts(amount_text)

    return CatalogProduct(
        sku=sku,
        title=title,
        carrier=carrier,
        source_sheet=sheet_name,
        amount_text=amount_text,
        fee_text=fee_text,
        bucket=bucket,
        min_amount=min_amount,
        max_amount=max_amount,
        fixed_amount=fixed_amount,
    )


def _parse_amounts(amount_text):
    matches = [float(item) for item in re.findall(r"\d+(?:\.\d+)?", amount_text or "")]
    if not matches:
        return None, None, None
    if len(matches) >= 2 and "-" in amount_text:
        return matches[0], matches[1], None
    return matches[0], matches[0], matches[0]


def _normalize_currency(value):
    text = str(value or "").strip()
    if not text:
        return ""
    if text.startswith("$"):
        return text
    number = _safe_float(text)
    return f"${number:.2f}" if number is not None else text


def _clean_number_text(value):
    text = str(value or "").strip()
    if text.endswith(".0"):
        return text[:-2]
    return text


def _safe_float(value):
    matches = re.findall(r"\d+(?:\.\d+)?", str(value or ""))
    if not matches:
        return None
    return float(matches[0])


def _safe_int(value):
    numeric = _safe_float(value)
    if numeric is None:
        return None
    return int(numeric)


def _split_multi_value(value):
    return [item.strip() for item in str(value or "").split(",") if item.strip()]


def _validity_label(days_text):
    days = _safe_int(days_text)
    if days is None:
        return "-"
    if days == 1:
        return "Day"
    if days == 30:
        return "Monthly"
    return f"{days} days"


def _format_esim_title(raw_title, display_country, data_gb_text, days_text):
    lowered = raw_title.lower()
    if "global package" in lowered:
        return raw_title
    if data_gb_text.lower() == "unlimited":
        return f"{display_country} Unlimited"
    if data_gb_text:
        return f"{display_country} {data_gb_text}GB"
    return re.sub(r"_\d{8}$", "", raw_title).strip()


def _carrier_image_filename(carrier):
    normalized = carrier.strip().lower()
    if normalized in IMAGE_ALIASES:
        return IMAGE_ALIASES[normalized]

    flattened = re.sub(r"[^a-z0-9]+", " ", normalized).strip()
    if flattened in IMAGE_ALIASES:
        return IMAGE_ALIASES[flattened]

    simplified = (
        flattened.replace(" wireless", "")
        .replace(" mobile", " mobile")
        .replace(" rtr", "")
        .strip()
    )
    if simplified in IMAGE_ALIASES:
        return IMAGE_ALIASES[simplified]

    for alias, filename in IMAGE_ALIASES.items():
        if alias in flattened or flattened in alias or alias in simplified or simplified in alias:
            return filename

    return "Domestic Topups.png"
