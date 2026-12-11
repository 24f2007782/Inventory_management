from datetime import timedelta

from extensions import db
from models import Customer, Product, StockMovement, Supplier, ist_today


# All 28 standard Indian Bio-Combinations (BC-1 to BC-28)
BIOCOMBINATIONS = [
    ("BC-1 (Anaemia)", "Calcarea Phos 3X + Ferrum Phos 3X + Natrum Mur 6X + Kali Phos 3X", "25 g", 68.0, 95.0),
    ("BC-2 (Asthma)", "Kali Phos 3X + Magnesia Phos 3X + Natrum Mur 6X + Natrum Sulph 3X", "25 g", 68.0, 95.0),
    ("BC-3 (Colic)", "Magnesia Phos 3X + Calcarea Phos 3X + Natrum Sulph 3X + Ferrum Phos 3X", "25 g", 68.0, 95.0),
    ("BC-4 (Constipation)", "Calcarea Fluor 3X + Kali Mur 3X + Natrum Mur 3X + Silicea 6X", "25 g", 68.0, 95.0),
    ("BC-5 (Coryza / Cold)", "Ferrum Phos 3X + Kali Mur 3X + Natrum Mur 6X + Kali Sulph 3X", "25 g", 68.0, 95.0),
    ("BC-6 (Cough, Cold & Catarrh)", "Ferrum Phos 3X + Kali Mur 3X + Magnesia Phos 3X + Natrum Mur 6X + Natrum Sulph 3X", "25 g", 68.0, 95.0),
    ("BC-7 (Diabetes)", "Calcarea Phos 3X + Ferrum Phos 3X + Kali Phos 3X + Natrum Phos 3X + Natrum Sulph 3X", "25 g", 72.0, 100.0),
    ("BC-8 (Diarrhoea)", "Calcarea Phos 3X + Ferrum Phos 3X + Kali Phos 3X + Kali Sulph 3X + Magnesia Phos 3X + Natrum Sulph 3X", "25 g", 68.0, 95.0),
    ("BC-9 (Dysentery)", "Ferrum Phos 3X + Kali Mur 3X + Kali Phos 3X + Magnesia Phos 3X", "25 g", 68.0, 95.0),
    ("BC-10 (Enlarged Tonsils)", "Calcarea Phos 3X + Ferrum Phos 3X + Kali Mur 3X", "25 g", 68.0, 95.0),
    ("BC-11 (Fever)", "Ferrum Phos 3X + Kali Mur 3X + Kali Sulph 3X + Natrum Mur 3X + Natrum Sulph 3X", "25 g", 68.0, 95.0),
    ("BC-12 (Headache)", "Ferrum Phos 3X + Kali Phos 3X + Magnesia Phos 3X + Natrum Mur 3X", "25 g", 68.0, 95.0),
    ("BC-13 (Leucorrhoea)", "Calcarea Phos 3X + Kali Phos 3X + Kali Sulph 3X + Natrum Mur 3X", "25 g", 68.0, 95.0),
    ("BC-14 (Measles)", "Ferrum Phos 3X + Kali Mur 3X + Kali Sulph 3X", "25 g", 68.0, 95.0),
    ("BC-15 (Menstruation Troubles)", "Calcarea Phos 3X + Ferrum Phos 3X + Kali Phos 3X + Kali Sulph 3X + Magnesia Phos 3X", "25 g", 68.0, 95.0),
    ("BC-16 (Nervous Exhaustion)", "Calcarea Phos 3X + Ferrum Phos 3X + Kali Phos 3X + Magnesia Phos 3X + Natrum Mur 3X", "25 g", 72.0, 100.0),
    ("BC-17 (Piles / Haemorrhoids)", "Calcarea Fluor 3X + Ferrum Phos 3X + Kali Mur 3X + Kali Phos 3X", "25 g", 68.0, 95.0),
    ("BC-18 (Pyorrhoea)", "Calcarea Fluor 3X + Calcarea Sulph 3X + Silicea 6X", "25 g", 68.0, 95.0),
    ("BC-19 (Rheumatism)", "Ferrum Phos 3X + Kali Sulph 3X + Magnesia Phos 3X + Natrum Sulph 3X", "25 g", 72.0, 100.0),
    ("BC-20 (Skin Diseases)", "Calcarea Fluor 6X + Calcarea Sulph 6X + Kali Sulph 3X + Natrum Mur 6X + Natrum Sulph 3X", "25 g", 68.0, 95.0),
    ("BC-21 (Teething Troubles)", "Calcarea Phos 3X + Ferrum Phos 3X", "25 g", 68.0, 95.0),
    ("BC-22 (Scrofula)", "Calcarea Phos 3X + Ferrum Phos 3X + Kali Mur 3X + Silicea 6X", "25 g", 68.0, 95.0),
    ("BC-23 (Toothache)", "Calcarea Fluor 3X + Ferrum Phos 3X + Magnesia Phos 3X", "25 g", 68.0, 95.0),
    ("BC-24 (Tonic for Nerves & Brain)", "Calcarea Phos 3X + Ferrum Phos 3X + Kali Phos 3X + Magnesia Phos 3X + Natrum Phos 3X", "25 g", 72.0, 100.0),
    ("BC-25 (Acidity, Flatulence & Indigestion)", "Natrum Phos 3X + Natrum Sulph 3X + Silicea 12X", "25 g", 68.0, 95.0),
    ("BC-26 (Easy Parturition)", "Calcarea Fluor 3X + Calcarea Phos 3X + Kali Phos 3X + Magnesia Phos 3X", "25 g", 72.0, 100.0),
    ("BC-27 (Lack of Vitality)", "Calcarea Phos 6X + Kali Phos 3X + Natrum Mur 6X", "25 g", 72.0, 100.0),
    ("BC-28 (General Tonic - All 12 Salts)", "All 12 Schussler Bio-Chemic Tissue Salts", "25 g", 78.0, 110.0),
]

# All 12 Schussler Bio-Chemic Tissue Salts
BIOCHEMICS = [
    ("Calcarea Fluorica", "Calcium Fluoride", "6X", "25 g", 62.0, 90.0),
    ("Calcarea Phosphorica", "Calcium Phosphate", "6X", "25 g", 62.0, 90.0),
    ("Calcarea Phosphorica", "Calcium Phosphate", "6X", "450 g", 340.0, 480.0),
    ("Calcarea Sulphurica", "Calcium Sulphate", "6X", "25 g", 62.0, 90.0),
    ("Ferrum Phosphoricum", "Iron Phosphate", "6X", "25 g", 62.0, 90.0),
    ("Kali Muriaticum", "Potassium Chloride", "6X", "25 g", 62.0, 90.0),
    ("Kali Phosphoricum", "Potassium Phosphate", "6X", "25 g", 62.0, 90.0),
    ("Kali Phosphoricum", "Potassium Phosphate", "6X", "450 g", 340.0, 480.0),
    ("Kali Sulphuricum", "Potassium Sulphate", "6X", "25 g", 62.0, 90.0),
    ("Magnesia Phosphorica", "Magnesium Phosphate", "6X", "25 g", 62.0, 90.0),
    ("Magnesia Phosphorica", "Magnesium Phosphate", "12X", "25 g", 65.0, 95.0),
    ("Natrum Muriaticum", "Sodium Chloride", "6X", "25 g", 62.0, 90.0),
    ("Natrum Phosphoricum", "Sodium Phosphate", "6X", "25 g", 62.0, 90.0),
    ("Natrum Sulphuricum", "Sodium Sulphate", "6X", "25 g", 62.0, 90.0),
    ("Silicea", "Silicic Acid", "6X", "25 g", 62.0, 90.0),
    ("Silicea", "Silicic Acid", "12X", "25 g", 65.0, 95.0),
]

# Standard Mother Tinctures (Q) in Indian bottle sizes (30 ml, 100 ml, 450 ml)
MOTHER_TINCTURES = [
    ("Alfalfa Q", "Medicago sativa", "30 ml", 78.0, 115.0),
    ("Alfalfa Q", "Medicago sativa", "100 ml", 195.0, 285.0),
    ("Arnica Montana Q", "Arnica montana", "30 ml", 82.0, 120.0),
    ("Arnica Montana Q", "Arnica montana", "100 ml", 210.0, 310.0),
    ("Ashwagandha Q", "Withania somnifera", "30 ml", 78.0, 115.0),
    ("Ashwagandha Q", "Withania somnifera", "100 ml", 190.0, 275.0),
    ("Avena Sativa Q", "Avena sativa", "30 ml", 80.0, 118.0),
    ("Berberis Aquifolium Q", "Berberis aquifolium", "30 ml", 85.0, 125.0),
    ("Berberis Vulgaris Q", "Berberis vulgaris", "30 ml", 82.0, 120.0),
    ("Berberis Vulgaris Q", "Berberis vulgaris", "100 ml", 210.0, 310.0),
    ("Calendula Officinalis Q", "Calendula officinalis", "30 ml", 76.0, 112.0),
    ("Calendula Officinalis Q", "Calendula officinalis", "450 ml", 640.0, 920.0),
    ("Cantharis Q", "Lytta vesicatoria", "30 ml", 88.0, 130.0),
    ("Carduus Marianus Q", "Silybum marianum", "30 ml", 90.0, 135.0),
    ("Chelidonium Majus Q", "Chelidonium majus", "30 ml", 82.0, 120.0),
    ("China Officinalis Q", "Cinchona officinalis", "30 ml", 80.0, 118.0),
    ("Crataegus Oxyacantha Q", "Crataegus oxyacantha", "30 ml", 84.0, 125.0),
    ("Damiana Q", "Turnera diffusa", "30 ml", 92.0, 138.0),
    ("Echinacea Angustifolia Q", "Echinacea angustifolia", "30 ml", 95.0, 140.0),
    ("Euphrasia Officinalis Q", "Euphrasia officinalis", "30 ml", 84.0, 124.0),
    ("Ginkgo Biloba Q", "Ginkgo biloba", "30 ml", 110.0, 165.0),
    ("Hamamelis Virginica Q", "Hamamelis virginica", "30 ml", 84.0, 124.0),
    ("Hydrastis Canadensis Q", "Hydrastis canadensis", "30 ml", 145.0, 215.0),
    ("Hypericum Perforatum Q", "Hypericum perforatum", "30 ml", 82.0, 120.0),
    ("Justicia Adhatoda Q", "Adhatoda vasica", "30 ml", 75.0, 110.0),
    ("Kalmegh Q", "Andrographis paniculata", "30 ml", 74.0, 108.0),
    ("Passiflora Incarnata Q", "Passiflora incarnata", "30 ml", 86.0, 128.0),
    ("Phytolacca Berry Q", "Phytolacca decandra (Berry)", "30 ml", 95.0, 140.0),
    ("Rauwolfia Serpentina Q", "Rauwolfia serpentina", "30 ml", 90.0, 135.0),
    ("Sabal Serrulata Q", "Serenoa repens", "30 ml", 98.0, 145.0),
    ("Senega Q", "Polygala senega", "30 ml", 88.0, 130.0),
    ("Syzygium Jambolanum Q", "Syzygium cumini", "30 ml", 78.0, 115.0),
    ("Syzygium Jambolanum Q", "Syzygium cumini", "100 ml", 195.0, 285.0),
    ("Thuja Occidentalis Q", "Thuja occidentalis", "30 ml", 82.0, 120.0),
]

# Classic Homeopathic Dilutions in Indian standard potencies & bottle sizes
DILUTIONS_CORE = [
    ("Aconitum Napellus", "Aconitum napellus"),
    ("Allium Cepa", "Allium cepa"),
    ("Aloe Socotrina", "Aloe socotrina"),
    ("Antimonium Crudum", "Antimonium crudum"),
    ("Antimonium Tartaricum", "Antimonium tartaricum"),
    ("Apis Mellifica", "Apis mellifera"),
    ("Argentum Nitricum", "Argentum nitricum"),
    ("Arnica Montana", "Arnica montana"),
    ("Arsenicum Album", "Arsenicum album"),
    ("Belladonna", "Atropa belladonna"),
    ("Bryonia Alba", "Bryonia alba"),
    ("Calcarea Carbonica", "Calcium carbonicum Hahnemanni"),
    ("Cantharis", "Lytta vesicatoria"),
    ("Carbo Vegetabilis", "Carbo vegetabilis"),
    ("Causticum", "Causticum Hahnemanni"),
    ("Chamomilla", "Matricaria chamomilla"),
    ("China Officinalis", "Cinchona officinalis"),
    ("Cina", "Artemisia cina"),
    ("Colocynthis", "Citrullus colocynthis"),
    ("Conium Maculatum", "Conium maculatum"),
    ("Drosera Rotundifolia", "Drosera rotundifolia"),
    ("Dulcamara", "Solanum dulcamara"),
    ("Eupatorium Perfoliatum", "Eupatorium perfoliatum"),
    ("Gelsemium Sempervirens", "Gelsemium sempervirens"),
    ("Graphites", "Graphites"),
    ("Hepar Sulphuris", "Hepar sulphuris calcareum"),
    ("Hypericum Perforatum", "Hypericum perforatum"),
    ("Ignatia Amara", "Strychnos ignatii"),
    ("Ipecacuanha", "Cephaelis ipecacuanha"),
    ("Kali Bichromicum", "Kalium bichromicum"),
    ("Lachesis Mutus", "Lachesis muta"),
    ("Ledum Palustre", "Ledum palustre"),
    ("Lycopodium Clavatum", "Lycopodium clavatum"),
    ("Mercurius Solubilis", "Mercurius solubilis Hahnemanni"),
    ("Natrum Muriaticum", "Natrium muriaticum"),
    ("Nitricum Acidum", "Acidum nitricum"),
    ("Nux Vomica", "Strychnos nux-vomica"),
    ("Phosphorus", "Phosphorus"),
    ("Podophyllum Peltatum", "Podophyllum peltatum"),
    ("Pulsatilla Nigricans", "Anemone pulsatilla"),
    ("Rhus Toxicodendron", "Toxicodendron pubescens"),
    ("Ruta Graveolens", "Ruta graveolens"),
    ("Sepia Officinalis", "Sepia officinalis"),
    ("Silicea Terra", "Silicea"),
    ("Spongia Tosta", "Euspongia officinalis"),
    ("Staphysagria", "Delphinium staphisagria"),
    ("Sulphur", "Sulphur"),
    ("Thuja Occidentalis", "Thuja occidentalis"),
]

PATENT_AND_VEHICLES = [
    ("Alfalfa Tonic (Sugar Free)", "Alfalfa Q + Avena Sativa + Ginseng + Hydrastis", "Syrup / Tonic", "Patent Drops & Syrups", "Patent", "115 ml", "SBL", 105.0, 150.0),
    ("Alfalfa Tonic (Family Pack)", "Alfalfa Q + Avena Sativa + China + Kali Phos", "Syrup / Tonic", "Patent Drops & Syrups", "Patent", "450 ml", "SBL", 285.0, 410.0),
    ("Stobal Cough Syrup", "Pulsatilla + Rumex + Justicia + Ipecacuanha", "Syrup / Tonic", "Patent Drops & Syrups", "Patent", "115 ml", "SBL", 95.0, 135.0),
    ("Liv-T Liver Tonic", "Carduus Marianus + Chelidonium + Kalmegh + Podophyllum", "Syrup / Tonic", "Patent Drops & Syrups", "Patent", "115 ml", "SBL", 105.0, 145.0),
    ("Dr. Reckeweg R-1 (Inflammation)", "Apis + Belladonna + Hepar Sulph + Lachesis", "Patent Drops", "Patent Drops & Syrups", "Combination", "22 ml", "Dr. Reckeweg", 215.0, 285.0),
    ("Dr. Reckeweg R-41 (Vitality)", "Acidum Phos + Agnus Castus + Damiana + Ginseng", "Patent Drops", "Patent Drops & Syrups", "Combination", "22 ml", "Dr. Reckeweg", 225.0, 295.0),
    ("Cineraria Maritima Eye Drops", "Senecio Cineraria (Alcohol Free)", "Eye / Ear Drops", "Patent Drops & Syrups", "Patent", "10 ml", "Dr. Willmar Schwabe India", 115.0, 165.0),
    ("Calendula Antiseptic Ointment", "Calendula Officinalis Q Base", "Ointment / Cream", "External / Ointments", "Q Base", "25 g", "SBL", 55.0, 80.0),
    ("Topi Arnica Cream", "Arnica Montana Extract", "Ointment / Cream", "External / Ointments", "Q Base", "25 g", "Dr. Willmar Schwabe India", 72.0, 105.0),
    ("Pharma Globules No. 30 (Sugar Pills)", "Unmedicated Cane Sugar Globules Size 30", "Globules / Vehicle", "Globules & Vehicles", "Vehicle", "450 g", "Bakson's", 95.0, 140.0),
    ("Pharma Globules No. 40 (Sugar Pills)", "Unmedicated Cane Sugar Globules Size 40", "Globules / Vehicle", "Globules & Vehicles", "Vehicle", "450 g", "Bakson's", 95.0, 140.0),
]


def seed_indian_homeopathy_catalog():
    """Populate Indian standard Homeopathic suppliers, clinics, and remedies when empty."""
    if Supplier.query.count() == 0:
        db.session.add_all([
            Supplier(
                name="SBL Regional Stockist - West India",
                contact_person="Rajesh Sharma",
                phone="+91 98201 11223",
                email="orders@sblstockist.local",
                address="Plot 18, MIDC Pharma Park, Mumbai, Maharashtra",
                license_no="MH-HOM-DL-20C-8841",
                payment_terms="Net 30",
            ),
            Supplier(
                name="Schwabe & Bakson Homoeo Distributors",
                contact_person="Priya Nair",
                phone="+91 98450 22334",
                email="supply@homoeodist.local",
                address="72 Residency Road, Bengaluru, Karnataka",
                license_no="KA-HOM-DL-20C-4410",
                payment_terms="Net 15",
            ),
        ])
        db.session.flush()

    first_supplier = Supplier.query.order_by(Supplier.id).first()
    second_supplier = Supplier.query.order_by(Supplier.id.desc()).first()

    if Customer.query.count() == 0:
        db.session.add_all([
            Customer(
                name="Dr. Ananya Deshmukh",
                customer_type="Clinic / Pharmacy",
                clinic_name="Sanjeevani Homoeo Clinic",
                license_no="MH-HOM-1092",
                address="12 MG Road, Pune, Maharashtra",
                phone="+91 98220 33445",
                email="sanjeevani@clinic.local",
            ),
            Customer(
                name="Dr. Suresh Kulkarni",
                customer_type="Clinic / Pharmacy",
                clinic_name="Arogya Homoeopathic Dispensary",
                license_no="KA-HOM-2041",
                address="45 Indiranagar 100ft Rd, Bengaluru, Karnataka",
                phone="+91 98801 55667",
                email="arogya@clinic.local",
            ),
        ])

    if Product.query.count() > 0:
        db.session.commit()
        return

    today = ist_today()
    items = []
    brands_cycle = ["SBL", "Dr. Willmar Schwabe India", "Bakson's", "Medisynth", "Wheezal"]

    # 1. Bio-Combinations BC-1 to BC-28
    for idx, (name, comp, size, cost, mrp) in enumerate(BIOCOMBINATIONS, start=1):
        qty = 6 if idx in (5, 11, 25) else 28
        items.append(
            Product(
                sku=f"HOM-BC-{idx:02d}",
                hsn_code="30049014",
                name=name,
                generic_name=comp,
                dosage_form="Bio-Combination (BC)",
                potency="BC",
                pack_size=size,
                manufacturer=brands_cycle[idx % 2],
                category="Bio-Combinations (BC)",
                rack_location=f"BC-{(idx - 1) // 7 + 1}",
                batch_number=f"BC{idx:02d}-2601",
                expiry_date=today + timedelta(days=900 + idx * 10),
                quantity=qty,
                reorder_level=10,
                purchase_price=cost,
                sale_price=mrp,
                supplier_id=first_supplier.id if first_supplier else None,
            )
        )

    # 2. 12 Bio-Chemic Tissue Salts
    for idx, (name, comp, potency, size, cost, mrp) in enumerate(BIOCHEMICS, start=1):
        items.append(
            Product(
                sku=f"HOM-BIO-{idx:02d}",
                hsn_code="30049014",
                name=name,
                generic_name=comp,
                dosage_form="Bio-Chemic Tablet",
                potency=potency,
                pack_size=size,
                manufacturer="Dr. Willmar Schwabe India" if idx % 2 == 0 else "SBL",
                category="Bio-Chemic",
                rack_location=f"BIO-{(idx - 1) // 6 + 1}",
                batch_number=f"BIO{idx:02d}-2602",
                expiry_date=today + timedelta(days=1100 + idx * 12),
                quantity=18 if size == "25 g" else 5,
                reorder_level=8 if size == "25 g" else 3,
                purchase_price=cost,
                sale_price=mrp,
                supplier_id=second_supplier.id if second_supplier else None,
            )
        )

    # 3. Mother Tinctures (Q)
    for idx, (name, comp, size, cost, mrp) in enumerate(MOTHER_TINCTURES, start=1):
        qty = 4 if idx in (3, 19) else (22 if size == "30 ml" else 8)
        exp_days = 40 if idx == 15 else (850 + idx * 8)
        items.append(
            Product(
                sku=f"HOM-MT-{idx:03d}",
                hsn_code="30049014",
                name=name,
                generic_name=comp,
                dosage_form="Mother Tincture (Q)",
                potency="Q (Mother Tincture)",
                pack_size=size,
                manufacturer=brands_cycle[idx % len(brands_cycle)],
                category="Mother Tinctures (Q)",
                rack_location=f"MT-{(idx - 1) // 8 + 1}",
                batch_number=f"MT{idx:03d}-2511",
                expiry_date=today + timedelta(days=exp_days),
                quantity=qty,
                reorder_level=6,
                purchase_price=cost,
                sale_price=mrp,
                is_on_sale=(idx in (1, 15)),
                discount_percent=10.0 if idx in (1, 15) else 0.0,
                supplier_id=first_supplier.id if idx % 2 == 0 and first_supplier else (second_supplier.id if second_supplier else None),
            )
        )

    # 4. Dilutions across standard Indian potencies (30C, 200C, 1M) & sizes (10 ml, 30 ml, 100 ml)
    dil_seq = 1
    for idx, (name, comp) in enumerate(DILUTIONS_CORE, start=1):
        # 30C (30 ml) for all 48 remedies
        items.append(
            Product(
                sku=f"HOM-DIL-{dil_seq:03d}",
                hsn_code="30049014",
                name=name,
                generic_name=comp,
                dosage_form="Dilution",
                potency="30C",
                pack_size="30 ml",
                manufacturer=brands_cycle[idx % len(brands_cycle)],
                category="Dilutions",
                rack_location=f"D30-{(idx - 1) // 10 + 1}",
                batch_number=f"D30-{idx:03d}A",
                expiry_date=today + timedelta(days=45 if idx == 10 else 1000 + idx * 5),
                quantity=6 if idx in (8, 37) else 25,
                reorder_level=8,
                purchase_price=68.0,
                sale_price=100.0,
                supplier_id=first_supplier.id if first_supplier else None,
            )
        )
        dil_seq += 1

        # 200C (30 ml) for top 24 polychrests
        if idx <= 24:
            items.append(
                Product(
                    sku=f"HOM-DIL-{dil_seq:03d}",
                    hsn_code="30049014",
                    name=name,
                    generic_name=comp,
                    dosage_form="Dilution",
                    potency="200C",
                    pack_size="30 ml",
                    manufacturer="Dr. Willmar Schwabe India" if idx % 2 == 0 else "SBL",
                    category="Dilutions",
                    rack_location=f"D200-{(idx - 1) // 8 + 1}",
                    batch_number=f"D200-{idx:03d}B",
                    expiry_date=today + timedelta(days=1100 + idx * 6),
                    quantity=18,
                    reorder_level=6,
                    purchase_price=74.0,
                    sale_price=110.0,
                    supplier_id=second_supplier.id if second_supplier else None,
                )
            )
            dil_seq += 1

        # 1M (10 ml / 30 ml) for top 12 constitutional remedies
        if idx <= 12:
            pack = "10 ml" if idx % 2 == 1 else "30 ml"
            cost, mrp = (62.0, 95.0) if pack == "10 ml" else (92.0, 135.0)
            items.append(
                Product(
                    sku=f"HOM-DIL-{dil_seq:03d}",
                    hsn_code="30049014",
                    name=name,
                    generic_name=comp,
                    dosage_form="Dilution",
                    potency="1M",
                    pack_size=pack,
                    manufacturer="Dr. Willmar Schwabe India",
                    category="Dilutions",
                    rack_location="D1M-1",
                    batch_number=f"D1M-{idx:03d}C",
                    expiry_date=today + timedelta(days=1200 + idx * 7),
                    quantity=10,
                    reorder_level=4,
                    purchase_price=cost,
                    sale_price=mrp,
                    supplier_id=second_supplier.id if second_supplier else None,
                )
            )
            dil_seq += 1

    # 5. Patent Drops, Syrups, Ointments, Eye Drops & Globules
    for idx, (name, comp, form_name, cat, potency, size, maker, cost, mrp) in enumerate(PATENT_AND_VEHICLES, start=1):
        items.append(
            Product(
                sku=f"HOM-PAT-{idx:02d}",
                hsn_code="30049014",
                name=name,
                generic_name=comp,
                dosage_form=form_name,
                potency=potency,
                pack_size=size,
                manufacturer=maker,
                category=cat,
                rack_location=f"PAT-{(idx - 1) // 5 + 1}",
                batch_number=f"PAT{idx:02d}-2601",
                expiry_date=today + timedelta(days=720 + idx * 15),
                quantity=15,
                reorder_level=5,
                purchase_price=cost,
                sale_price=mrp,
                is_on_sale=(idx == 1),
                discount_percent=10.0 if idx == 1 else 0.0,
                supplier_id=first_supplier.id if first_supplier else None,
            )
        )

    db.session.add_all(items)
    db.session.flush()

    for product in items:
        db.session.add(
            StockMovement(
                product_id=product.id,
                product_name=f"{product.name} ({product.potency} / {product.pack_size})",
                batch_number=product.batch_number,
                movement_type="INITIAL",
                quantity_delta=product.quantity,
                balance_after=product.quantity,
                reference="Initial Indian Homeopathy catalog",
                username_snapshot="superadmin",
            )
        )

    db.session.commit()
