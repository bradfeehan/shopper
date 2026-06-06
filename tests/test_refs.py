from shop.refs import listing_ref


def test_listing_ref_from_handle():
    ref = listing_ref(
        "HB",
        "https://habitatpets.com.au/products/breeders-choice-30ltr",
    )
    assert ref == "l_HB_breeders-choice-30ltr"
