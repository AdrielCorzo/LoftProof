# Data Sources and Verification

Version 18 · December 11, 2026

## 1. Where the information comes from
LoftProof combines two kinds of information:
- Public race and one loft race information.
- Information uploaded by breeders and organizers, which is the responsibility of whoever uploads it.

## 2. How we obtain public information
- Before importing data from a site we check its robots.txt file and its terms of use. If the terms prohibit automated extraction, we do not import that site unless we sign an agreement with its owner.
- We only access public pages: never password-protected areas, and we do not circumvent blocks or technical limits.
- Our importer identifies itself as “LoftProofBot”, limits how often it visits (at least 3 seconds between pages of the same site, or longer if its robots.txt asks), only reads pages of the registered site and stops if the owner asks or if robots.txt forbids it.
- When a site keeps the chosen season in a session cookie, we use it only while reading those pages and do not keep it. We never log in to the site.
- From one loft races we only import races longer than 100 miles (160.9 km): the final, the hot spots and any other race of that distance. Training flights and shorter races are not imported and count toward no score. The number of pigeons in each race is the number basketed that the source publishes; if it does not publish it, the number of pigeons in its results. The distance is the one the source publishes.
- Race results are read again for up to 5 days after the race date, because sources correct them; after that they are closed and only our team can import them again.
- If the same race appears on two sites (for example, the one loft race website and a results aggregator), we recognize it by the date, name, distance, number of pigeons and, above all, because the pigeons and their placings match. It is stored once for scoring; the copy is marked as a duplicate.
- Results are added only by LoftProof. Breeders cannot upload or modify results. If a result of a pigeon or a youngster is missing, the breeder can write to contact@loftproof.com with the ring, the race, the date and a link to the published results; the team checks it and, if it is correct, adds it manually. That result counts the same as an imported one and is recorded in the chained ledger.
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
- Each pair is declared for a region: the area where its youngsters fly, which may differ from the country where the breeder lives (for example, if the youngsters go to a one loft race in another country). We store the date and time each youngster was declared in its pair; if it is moved to another pair, the date of the move counts.
- Breeders may enter the ring series they bought for each year. They are only used to work out what share of those rings they declared as youngsters ("complete loft").
- Before a pedigree is saved, the uploader reviews the data and declares that it is true. That declaration is recorded with the date, the Terms version and the fingerprint in the chained ledger.

## 5. How we verify
- A link is marked as verified when there is evidence in the system: a previously verified link, the breeder's youngster declaration or a DNA test.
- Without evidence, the link stays as "no evidence yet" and counts at half weight in scores.
- If the information contradicts a record, the link becomes "disputed" and does not count. Being disputed does not mean anyone is lying.
- Artificial intelligence reads documents and suggests resolutions; decisions on disputes and accounts are made by a person.

## 6. Family score
The 0–100 score is calculated with a method published on the platform (“FAQ”), from the pigeon's own results and its relatives' results (parents, offspring, siblings, half-siblings, grandparents, grandchildren, uncles and aunts, nephews and nieces, and cousins), weighted by kinship, race type, field size, age and verification. It is stored with 4 decimals and shown with 2. It is a statistical estimate, not a guarantee of performance.
- Only races with at least 100 pigeons count toward scores. Smaller races are shown in the results but do not score.
- A race in which the pigeon was lost counts in its average with a low performance (below the last bird to arrive): with 4 races and one lost, all 4 are averaged. If a one loft race website only publishes the birds that arrived, a pigeon that flew a race of that one loft race and does not appear in any later one is counted as lost in the next one; if the website publishes its lost birds, we use those.
- A pigeon gets a score if it flew at least 2 races that count (being lost also counts) or if at least 2 of its youngsters raced. Otherwise it shows “no score” and is left out of the rankings.
- If two pigeons or two pairs tie on score and confidence, race results decide: if they raced together, the one that placed better in the last race both flew; if not, the one with the better result in its last race, taking into account how many pigeons competed. The ring number never breaks a tie.
- Field size has no cap: a race with more pigeons counts more (for example, 10,000 pigeons count more than 1,000). The value grows more and more slowly with the number of pigeons.
- Each pigeon has an overall score, with all its races, and one for each distance: sprint, middle distance and long distance. The cut-offs follow the AU (American Racing Pigeon Union): middle distance from 250 miles, long distance from 350 miles, and sprint below 250 miles. The distance is the one the source publishes; races without a published distance only count in the overall score.

### Breeding pair ranking
- The ranking is by region. Each region's breeding, young bird season and old bird season dates are published on the platform. There is one region per country. In some of them the start of the young bird season is an estimate based on the country's usual calendar: it is shown as a "provisional date" and may change once we confirm it against the calendar of its federation or clubs.
- A pair enters the ranking of the region where a breeder declared it. Only pigeons declared as youngsters of their pair (with the same parents recorded in LoftProof) before the first day of that region's young bird season count, and only their races after the declaration. An adult pigeon counts if it was declared on time as a youngster; otherwise it never counts. Anything declared later stays in the breeder's loft but does not add to the ranking.
- A youngster declared on time that its breeder marks as lost or dead, and that has no results, counts as a lost pigeon in its pair's "all offspring" score.
- Its score comes from the results of that family: the pair's own offspring count most; then offspring of only one of them, siblings, parents and their own results; and with less weight, grandchildren, nephews and nieces, half-siblings, grandparents, uncles and aunts, and cousins.
- Each result is valued by the placing and the number of pigeons that competed. A relative with many results weighs more than one with a single result.
- Each pair has two overall scores: one with all offspring, in which the race where a pigeon was lost counts with a low performance, and one "without losses", which removes the races where each pigeon was lost. A youngster lost in the final still contributes its earlier races to both: its performance is the average of its races, weighted by the type and field size of each. The ranking can be sorted by either.
- To enter the ranking, a pair needs at least 2 youngsters declared on time with results (and, in the "without losses" order, at least 2 that were not lost). Next to the score we show how many youngsters and seasons are behind it.
- There is a main ranking and an open ranking. The main ranking only includes pairs whose youngsters come from years with a "complete loft": the breeder declared as youngsters at least 90% of the rings they said they bought that year. The open ranking includes every pair with enough data.
- The current ranking counts the races of the current season and the 2 previous ones; each season back, a result weighs 10 % less, and youngsters from 3 or more seasons ago no longer count for the breeders. Each year's ranking only uses the results of that year's races and remains as a record. It can also be viewed with all races, only as youngsters (their first season in the region) or only as old birds.
- The exact values are published under “FAQ” and may change; every change is recorded.

### Manual adjustments
The team may add or subtract a limited number of points to correct a confirmed data error (for example, a result duplicated in the source) and may remove a pigeon or a pair from the ranking while reviewing a possible error or fraud. The adjustment and its reason are shown on the page and recorded in the chained ledger.

### Inbreeding of a pair (“Pairing”)
- Anyone with an account can test a pair before putting it together. We calculate the inbreeding of the youngster it would produce with Wright's coefficient: for each ancestor the cock and the hen share, and for each pair of paths to it that does not repeat a pigeon, we add (½) raised to the generations travelled plus one, multiplied by 1 plus that ancestor's own inbreeding.
- We use the parents recorded in LoftProof, up to 10 generations of the youngster. Rejected links do not count; unverified or disputed links do, which is why we also show the figure with verified links only when it differs.
- A missing ancestor counts as unrelated to everyone, so the result is a minimum. Next to the figure we show how much of the pedigree we know in each generation.
- It only works with pigeons the account can see in full: its own, those in its loft and those it has unlocked. We do not store the pairs that are tested.
- It is an estimate, not a guarantee of the ancestry, health or performance of any youngster.

## 7. PDF pedigree and verification code
- The PDF pedigree reflects what LoftProof had on record on the day of the download: a 4-generation tree with each pigeon's score, link status and best results, followed by the results of the pigeon and its relatives. It only includes results from sources that allow importing them.
- Pigeons with verified links and those without proof yet both appear. Each one shows its status ("Verified", "No evidence yet", "Disputed" or "Link rejected") and the first page of the PDF explains what each one means and how much it counts in the score.
- Each PDF carries a verification code and a QR code. We keep a copy of the printed data and its digital fingerprint (SHA-256). At loftproof.com/verificar anyone can check that the PDF was generated by LoftProof and that the record was not altered, by comparing the data with the paper.
- If the data changes later (a new result, a verified link or a dispute), the PDF already downloaded does not change: to see the latest, check the pigeon's current page.

## 8. Disputes
- When two declarations clash, we notify the parties and ask for evidence: breeder confirmation, invoice, ring transfer or DNA test.
- Disputes are resolved by the parties between themselves, in the case chat: whoever made the declaration can withdraw it and the notified breeder can accept it.
- If 3 months pass without agreement, or if both parties state there is no agreement, the LoftProof team decides on the evidence available.
- The cost of a DNA test is paid by whoever requests it, unless the admin decides otherwise.

## 9. Fraud prevention
If an account accumulates three pedigrees that conflict with verified records, new pedigree uploads are stopped and a review opens. We explain the reason and how to complain, and an admin reviews the case before any final decision.

Artificial intelligence checks that each uploaded photo is a pedigree or a pigeon record. Three photos in a row that are not pause uploads for one hour; if this happens repeatedly, the account goes to admin review. A blurry or dark photo does not count as an infringement.

We automatically check the consistency of what breeders declare: youngsters declared after their first race, pairs with more youngsters than usual in a year, rings from a different year than the loft year, the same youngster declared in two pairs, and parents that do not match the recorded ones. These are signals for a person to review, not automatic decisions.

We limit searches and lookups per account and per connection to prevent bulk data extraction.

## 10. Corrections and removals
If you own a source, are a breeder or are a person mentioned and want information corrected or removed, write to contact@loftproof.com stating the race, the ring or the specific item.

## 11. One loft race and club directory
- Each listing is built from the organizer's public information (its official website or the pages where it announces its races): location, fees, dates, races and contact. We record the sources and the review date, which are shown on the listing.
- A listing is only published when the review is complete: the official website confirms the location, a public contact and, for a one loft race, the season's fees. What the organizer does not publish is left blank; we do not estimate anything.
- We only read automatically the websites whose robots.txt allows it. If a website does not allow it, the listing is completed by hand or with what the organizer sends us.
- The organizer can correct and update its listing with its user. We show when it confirmed the listing and we review it again.
- The organizer can upload its race results as Excel or CSV files, one file per race of 100 miles or more. It declares that they are the official results, the team reviews each file and only then is it imported; until then it does not count toward any score. Those races are shown as “uploaded by the organizer”.
- “Partner” is an organizer that shares its results with LoftProof.
- If the organizer asks to delete its listing, we remove it and delete its details; it can do so itself from the link in our emails or write to us. The full rules are in the Rules for one loft races and clubs.
