"""Reference data for the Replacement guide tab.

Every statement about how a natural colorant behaves comes from the two review papers below, which I read
(only the first part of each page could be retrieved, so statements are limited to what was visible).
Both papers are about FOOD colorants. Whether a colorant is approved, suitable or stable in a medicine is NOT
covered by them and is not claimed here. Items marked 'not covered' were not assessed in those papers.
"""

SOURCES = {
    "S1": "Divya, Joshi S, Appukuttan J, Chandrapala J, Majzoobi M (2025). Impact of Conventional and Advanced "
          "Techniques on Stability of Natural Food Colourants. Foods 14(18):3187. https://doi.org/10.3390/foods14183187",
    "S2": "Molina AK, Corrêa RCG, Prieto MA, Pereira C, Barros L (2023). Bioactive Natural Pigments' Extraction, "
          "Isolation, and Stability in Food Applications. Molecules 28(3):1200. https://pmc.ncbi.nlm.nih.gov/articles/PMC9920834/",
    "S3": "Thilakaratne R, et al. (2022). Exposures to FD&C synthetic color additives from over-the-counter medications "
          "and vitamins in United States children and pregnant women. https://pmc.ncbi.nlm.nih.gov/articles/PMC10541320/",
}

# Colorant classes: what the reviews say. Keys of 'weak' are the conditions to test.
COLORANTS = {
    "Carmine / cochineal": {
        "color": "Red", "solubility": "Water and alcohol", "origin": "Animal (insect) derived",
        "strengths": "Described as highly stable to heat, light and pH [S1].",
        "weak": "Allergenic potential noted [S1]; animal origin may not suit every patient.",
        "tests": ["Allergy and sourcing review"],
    },
    "Anthocyanins": {
        "color": "Red / Violet / Blue", "solubility": "Water", "origin": "Plant (fruit, vegetable)",
        "strengths": "Vivid red below about pH 3 [S1]; very stable below pH 2 [S2].",
        "weak": "Lose color on heating and in light; colorless forms above about pH 3.5-4.5; oxygen speeds loss [S1, S2].",
        "tests": ["pH of the formulation", "Heat during manufacturing", "Light exposure in storage", "Oxygen exclusion"],
    },
    "Betalains (beet)": {
        "color": "Red / Pink", "solubility": "Water", "origin": "Plant (beet)",
        "strengths": "Stable from about pH 3 to 7 [S1].",
        "weak": "Heat- and light-sensitive [S1].",
        "tests": ["Heat during manufacturing", "Light exposure in storage"],
    },
    "Carotenoids (beta-carotene)": {
        "color": "Yellow / Orange", "solubility": "Fat (not water)", "origin": "Plant or microbial",
        "strengths": "Stable in acidic conditions [S1]. In one example, encapsulated beta-carotene kept 73% after "
                     "heating versus 32% unencapsulated [S1].",
        "weak": "Highly vulnerable to oxidation; light-sensitive [S1]. Not water-soluble [S1].",
        "tests": ["Oxygen exclusion", "Light exposure in storage", "Encapsulation or dispersion for water-based products"],
    },
    "Curcumin (turmeric)": {
        "color": "Yellow", "solubility": "Poor in water [S1]", "origin": "Plant (turmeric)",
        "strengths": "Suited to low-water-activity products such as candies and gums [S2].",
        "weak": "Fades in light, especially in high water activity systems [S1, S2]; sensitive to metal ions [S1].",
        "tests": ["Light exposure in storage", "Water content of the product", "Metal ion contact"],
    },
    "Spirulina (phycocyanin)": {
        "color": "Blue", "solubility": "Water", "origin": "Cyanobacteria (algae)",
        "strengths": "A natural source of blue.",
        "weak": "Heat-, pH- and light-sensitive [S1]; performs poorly below about pH 4.5 or above 20% ethanol [S2].",
        "tests": ["pH of the formulation (above 4.5)", "Heat during manufacturing", "Light exposure in storage", "Alcohol content"],
    },
    "Chlorophylls": {
        "color": "Green", "solubility": "Fat (chlorophyll)", "origin": "Plant",
        "strengths": "Provides a natural green.",
        "weak": "Degrades with heat, light, oxygen and acid; losing magnesium turns it brown [S1, S2].",
        "tests": ["pH of the formulation", "Heat during manufacturing", "Light exposure in storage"],
    },
    "Annatto, paprika": {
        "color": "Yellow / Orange / Red", "solubility": "Not covered in the reviews read", "origin": "Plant",
        "strengths": "Not covered in the reviews read.",
        "weak": "Not covered in the reviews read.",
        "tests": ["Literature search needed"],
    },
}

# Which colorant classes could cover which hue (a starting list for a design brief, not a recommendation)
CANDIDATES_BY_FAMILY = {
    "Red": ["Carmine / cochineal", "Betalains (beet)", "Anthocyanins", "Annatto, paprika"],
    "Blue": ["Spirulina (phycocyanin)", "Anthocyanins"],
    "Yellow": ["Curcumin (turmeric)", "Carotenoids (beta-carotene)", "Annatto, paprika"],
    "Orange": ["Carotenoids (beta-carotene)", "Annatto, paprika"],
    "Green": ["Chlorophylls", "Spirulina (phycocyanin)"],
    "Violet": ["Anthocyanins"],
}

# Natural colorant names from analyze.NATURAL that already exist in labels, by hue
NATURAL_IN_DATA_BY_FAMILY = {
    "Red": ["Carmine/cochineal", "Beet/betanin", "Anthocyanin/grape skin", "Paprika/capsanthin"],
    "Blue": ["Spirulina"],
    "Yellow": ["Turmeric/curcumin", "Beta-carotene", "Annatto"],
    "Orange": ["Beta-carotene", "Annatto", "Paprika/capsanthin"],
    "Green": ["Chlorophyllin", "Spirulina"],
    "Violet": ["Anthocyanin/grape skin"],
}

# What each dosage form means for the questions a formulator would ask (questions, not findings)
FORM_QUESTIONS = {
    "Tablet": "Dry solid: coating process heat, light in storage, and oxygen in the pack.",
    "Capsule": "Dry solid in a shell: light through the shell, oxygen, and compatibility with the shell material.",
    "Liquid": "Water-based: pH, light, microbial preservatives, and solubility of the colorant.",
    "Topical": "On the skin: the formulation base (water or oil) decides which colorant dissolves.",
    "Not stated": "Dosage form unknown: check the individual labels.",
}

DISCLAIMER = (
    "These are food-science findings, used here as a starting list of questions to test. They do not show that any "
    "colorant is approved for, or stable in, a particular medicine. Regulatory approval, safety and formulation "
    "testing are separate steps that need qualified laboratory and regulatory partners."
)
