from shop.refs import listing_ref


def test_listing_ref_from_handle():
    ref = listing_ref(
        "HB",
        "https://habitatpets.com.au/products/breeders-choice-30ltr",
    )
    assert ref == "l_HB_breeders-choice-30ltr"


def test_listing_ref_petcircle_slug():
    ref = listing_ref(
        "PC",
        "https://www.petcircle.com.au/product/breeders-choice-cat-litter",
    )
    assert ref == "l_PC_breeders-choice-cat-litter"


def test_listing_ref_petcircle_variant():
    ref = listing_ref(
        "PC",
        "https://www.petcircle.com.au/product/breeders-choice-cat-litter/fib0751",
    )
    assert ref == "l_PC_breeders-choice-cat-litter-fib0751"


def test_listing_ref_petbarn():
    ref = listing_ref(
        "PB",
        "https://www.petbarn.com.au/p/breeders-choice-cat-litter/117874",
    )
    assert ref == "l_PB_breeders-choice-cat-litter-117874"


def test_listing_ref_budget_pet_products():
    ref = listing_ref(
        "BP",
        "https://www.budgetpetproducts.com.au/product/breeders-choice-biodegradable-recycled-paper-litter-for-cats-30l12kg/7783",
    )
    assert ref == "l_BP_breeders-choice-biodegradable-recycled-paper-litter-for-cats-30l12kg-7783"


def test_listing_ref_mypetwarehouse_mpn():
    ref = listing_ref(
        "MW",
        "https://www.mypetwarehouse.com.au/breeders-choice-cat-litter/?mpn=132214000002",
    )
    assert ref == "l_MW_breeders-choice-cat-litter-mpn132214000002"


def test_listing_ref_petshopdirect():
    ref = listing_ref(
        "SD",
        "https://www.petshopdirect.com.au/shop/item/breeders-choice-cat-litter-30-litre",
    )
    assert ref == "l_SD_breeders-choice-cat-litter-30-litre"


def test_listing_ref_peto():
    ref = listing_ref(
        "PO",
        "https://peto.com.au/breeders-choice-cat-litter/",
    )
    assert ref == "l_PO_breeders-choice-cat-litter"
