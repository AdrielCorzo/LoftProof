# Data Sources and Verification

Version 8 · December 7, 2026

## 1. Where the information comes from
LoftProof combines two kinds of information:
- Public race and one loft race information.
- Information uploaded by breeders and organizers, which is the responsibility of whoever uploads it.

## 2. How we obtain public information
- Before importing data from a site we check its robots.txt file and its terms of use. If the terms prohibit automated extraction, we do not import that site unless we sign an agreement with its owner.
- We only access public pages: never password-protected areas, and we do not circumvent blocks or technical limits.
- Our importer identifies itself as “LoftProofBot”, limits how often it visits (at least 3 seconds between pages of the same site, or longer if its robots.txt asks), only reads pages of the registered site and stops if the owner asks or if robots.txt forbids it.
- When a site keeps the chosen season in a session cookie, we use it only while reading those pages and do not keep it. We never log in to the site.
- From one loft races we only import races longer than 100 miles (160.9 km): the final, the hot spots and any other race of that distance. Training flights and shorter races are not imported and count toward no score. The number of pigeons in each race is the number basketed that the source publishes, and the distance is the one the source publishes.
- Results are added only by LoftProof. Breeders cannot upload or modify results.
- If a pigeon in the results was not on LoftProof, it is created as “unclaimed”, with the loft named in the source, until its breeder claims it. If the loft in the source does not match the claiming account's, an administrator reviews it.
- We also receive results through data agreements or because the organizers upload them.
- Each race shows its permission status: allows import, data agreement, organizer uploads or not allowed. Races that do not allow it are not imported and count toward no score.

## 3. Public does not mean free of obligations
A result being public does not release us from protecting the personal data it contains, such as a breeder's name. We apply the Privacy Policy to that information, and anyone may object to its use or ask for it to be corrected.

## 4. Information uploaded by users
- Pedigrees, rings, loft records by year (numbered pairs, youngsters and pigeons), youngster declarations, sales and photos are uploaded by each breeder or organizer under their own responsibility.
- Rings are shown exactly as they appear in the source, in the pedigree or as the breeder writes them, without abbreviating them. Custom rings that do not follow the country-year-number format are also accepted. Provisional codes that some one loft races give to pigeons without a published ring (letters and digits without a year, such as KW020) are not rings and are not imported. When we import a race again, its results stay exactly as the source publishes them at that moment. To recognize the same pigeon even when each source writes its ring differently, LoftProof also uses an internal key that does not change what is shown.
- When reading a photo, artificial intelligence copies only what is written and leaves blank anything it cannot read clearly; it never completes rings. If the photo is not clear, we ask for another one. The breeder completes, checks and confirms with a checkbox before saving.
- A pair made of two pigeons of the same breeder counts as a youngster declaration and is evidence to verify their offspring. If either pigeon is not in their name, the pair stays only in their private loft and proves nothing.
- Before a pedigree is saved, the uploader reviews the data and declares that it is true. That declaration is recorded with the date, the Terms version and the fingerprint in the chained ledger.

## 5. How we verify
- A link is marked as verified when there is evidence in the system: a previously verified link, the breeder's youngster declaration or a DNA test.
- Without evidence, the link stays as "no evidence yet" and counts at half weight in scores.
- If the information contradicts a record, the link becomes "disputed" and does not count. Being disputed does not mean anyone is lying.
- Artificial intelligence reads documents and suggests resolutions; decisions on disputes and accounts are made by a person.

## 6. Family score
The 0–100 score is calculated with a method published on the platform (“FAQ”), from the pigeon's own results and its relatives' results (parents, offspring, siblings, half-siblings, grandparents, grandchildren, uncles and aunts, nephews and nieces, and cousins), weighted by kinship, race type, field size, age and verification. It is stored with 4 decimals and shown with 2. It is a statistical estimate, not a guarantee of performance.

### Breeding pair ranking
- A pair is a cock and a hen with registered offspring. Its score comes from the results of its whole family: the pair's own offspring count most; then offspring of only one of them, siblings, parents and their own results; and with less weight, grandchildren, nephews and nieces, half-siblings, grandparents, uncles and aunts, and cousins.
- Each result is valued by the placing and the number of pigeons that competed. A relative with many results weighs more than one with a single result, and a minimum number of relatives that have competed is required to enter the ranking.
- The ranking can be viewed by year (results of that year's races) or across all years.
- The exact values are published under “FAQ” and may change; every change is recorded.

### Manual adjustments
The team may add or subtract a limited number of points to correct a confirmed data error (for example, a result duplicated in the source) and may remove a pigeon or a pair from the ranking while reviewing a possible error or fraud. The adjustment and its reason are shown on the page and recorded in the chained ledger.

## 7. PDF pedigree and verification code
- The PDF pedigree reflects what LoftProof had on record on the day of the download: a 4-generation tree with each pigeon's score, link status and best results, followed by the results of the pigeon and its relatives. It only includes results from sources that allow importing them.
- Pigeons with verified links and those without proof yet both appear. Each one shows its status ("Verified", "No evidence yet", "Disputed" or "Link rejected") and the first page of the PDF explains what each one means and how much it counts in the score.
- Each PDF carries a verification code and a QR code. We keep a copy of the printed data and its digital fingerprint (SHA-256). At loftproof.cloud/verificar anyone can check that the PDF was generated by LoftProof and that the record was not altered, by comparing the data with the paper.
- If the data changes later (a new result, a verified link or a dispute), the PDF already downloaded does not change: to see the latest, check the pigeon's current page.

## 8. Disputes
- When two declarations clash, we notify the parties and ask for evidence: breeder confirmation, invoice, ring transfer or DNA test.
- Disputes are resolved by the parties between themselves, in the case chat: whoever made the declaration can withdraw it and the notified breeder can accept it.
- If 3 months pass without agreement, or if both parties state there is no agreement, the LoftProof team decides on the evidence available.
- The cost of a DNA test is paid by whoever requests it, unless the admin decides otherwise.

## 9. Fraud prevention
If an account accumulates three pedigrees that conflict with verified records, new pedigree uploads are stopped and a review opens. We explain the reason and how to complain, and an admin reviews the case before any final decision.

Artificial intelligence checks that each uploaded photo is a pedigree or a pigeon record. Three photos in a row that are not pause uploads for one hour; if this happens repeatedly, the account goes to admin review. A blurry or dark photo does not count as an infringement.

We limit searches and lookups per account and per connection to prevent bulk data extraction.

## 10. Corrections and removals
If you own a source, are a breeder or are a person mentioned and want information corrected or removed, write to contact@loftproof.cloud stating the race, the ring or the specific item.
