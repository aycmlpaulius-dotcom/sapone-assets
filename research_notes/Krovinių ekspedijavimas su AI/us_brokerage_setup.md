# Starting a US freight brokerage without trucks, including as a non-US resident

Compiled 2026-12-23. **Method limit that applies to everything below:** direct page fetching was blocked by this session's network settings (fmcsa.dot.gov, govinfo.gov and dlapiper.com all failed). Findings come from search-engine extracts of the linked pages, not from reading the full pages. Confidence tags: **[P]** primary source extract (regulator, court, SEC filing); **[S]** trade press, law firm or insurer; **[V]** vendor/marketing site, treat as indicative only.

## 1. What are the current FMCSA requirements, including 2026 changes?

### Takeaway
No trucks are needed. A broker needs a business entity, USDOT registration with broker authority, $75,000 of financial security (BMC-84 bond or BMC-85 trust) and a BOC-3 process agent filing. 2026 made this stricter: bond rules fully in force since Jan 16, registration moved to Motus with identity proofing in May, and a broker-transparency proposal was published Dec 10.

### Cited Findings
**Core requirements**
- Entity, USDOT number, broker authority (MC), $75,000 bond or trust, BOC-3 and UCR registration are the standard list; authority activates once bond and BOC-3 are on file [V] — [F5](https://f5-out.io/blog/how-to-start-a-freight-brokerage), [StartPermit](https://startpermit.com/blog/how-to-start-a-freight-brokerage/)
- Filing fee is $300 per authority type, non-refundable once accepted (OP-1 form instructions, 2025 posting) [P] — [FMCSA OP-1](https://www.fmcsa.dot.gov/sites/fmcsa.dot.gov/files/2025-09/OP-1%20Form.pdf)
- There is a 10-calendar-day protest period after publication. Process agent and security filings are due within 90 days of publication. Operations may not begin before authority is issued [P] — [FMCSA OP-1](https://www.fmcsa.dot.gov/sites/fmcsa.dot.gov/files/2025-09/OP-1%20Form.pdf), [OP-1(FF)](https://www.fmcsa.dot.gov/sites/fmcsa.dot.gov/files/2025-09/OP-1(FF)%20Form.pdf)
- A broker must designate a process agent in each state where it has an office or writes contracts; one blanket agent can cover all states [P] — [FMCSA OP-1](https://www.fmcsa.dot.gov/sites/fmcsa.dot.gov/files/2025-09/OP-1%20Form.pdf). Blanket BOC-3 service costs about $50 to $200 [V] — [BuySuretyBonds](https://buysuretybonds.com/learn/freight-broker-authority-non-us-applicants/)

**Financial responsibility rule (fully applicable from Jan 16, 2026)**
- If available security falls below $75,000, FMCSA serves notice and authority is suspended within 7 **business** days unless the broker proves the security was restored, the claim was satisfied otherwise, or the notice was wrong [P] — [49 CFR 387.307](https://www.ecfr.gov/current/title-49/subtitle-B/chapter-III/subchapter-B/part-387/subpart-C/section-387.307), [FMCSA compliance guide, Mar 2026](https://www.fmcsa.dot.gov/sites/fmcsa.dot.gov/files/2026-03/Broker%20and%20Freight%20Forwarder%20Rule%20Notification%20Educational%20and%20Compliance%20Guide.pdf). Some secondary and older texts say 7 calendar days; use the eCFR.
- The surety or trustee must notify FMCSA electronically within 2 business days of a drop below $75,000 [P] — [FMCSA overview](https://www.fmcsa.dot.gov/registration/broker-and-freight-forwarder-financial-responsibility-rule-overview-and-compliance)
- Loan and finance companies can no longer be BMC-85 trustees; eligible trustees include insured banks, trust companies and US branches of foreign banks [P] — [FMCSA presentation, Jan 2026](https://www.fmcsa.dot.gov/sites/fmcsa.dot.gov/files/2026-01/Broker%20and%20Freight%20Forwarder%20Rule%20Industry%20Presentation.pdf)
- Trust assets are limited to cash, US Treasury bonds, or irrevocable letters of credit from FDIC-insured institutions [V, consistent with FMCSA's statement that asset types are restricted] — [BuySuretyBonds](https://buysuretybonds.com/learn/freight-broker-authority-non-us-applicants/), [FMCSA overview](https://www.fmcsa.dot.gov/registration/broker-and-freight-forwarder-financial-responsibility-rule-overview-and-compliance)
- Violating providers face a penalty and a 3-year ban from providing broker security [P] — [Federal Register, Nov 16, 2023](https://www.govinfo.gov/content/pkg/FR-2023-11-16/html/2023-25312.htm)

**Motus registration system**
- Legacy registration systems yielded to Motus from May 14, 2026 [P] — [FMCSA](https://www.fmcsa.dot.gov/registration/move-motus)
- All new applicants must pass identity proofing: smartphone or tablet, government ID photo, face scan [P] — [Federal Register, Apr 29, 2026](https://www.federalregister.gov/documents/2026/04/29/2026-08334/availability-of-motus-fmcsas-new-registration-system)
- FMCSA planned a separate rulemaking to mandate Motus and eliminate the old forms; I found no evidence it is final [P for the plan] — [Federal Register](https://www.federalregister.gov/documents/2026/04/29/2026-08334/availability-of-motus-fmcsas-new-registration-system)

**Pending: broker transparency (PROPOSAL, not law)**
- Supplemental proposal published Dec 10, 2026; comments due Feb 8, 2027. It would require disclosure of transaction records within 5 business days of a request (the 2024 proposal said 48 hours) [P] — [Federal Register 2026-25048](https://www.federalregister.gov/documents/2026/12/10/2026-25048/transparency-in-property-broker-transactions)
- It would also require records at the broker's principal place of business, and platforms that arrange transport for compensation would generally need broker authority [P] — [Justia copy](https://regulations.justia.com/regulations/fedreg/2026/12/10/2026-25048.html)

### Inferences
- An AI "load matching" product that arranges truck transport for pay should be assumed to need broker authority. The Dec 2026 proposal makes this more explicit; it is not a route around licensing.
- Protest period plus security and BOC-3 filing suggests weeks rather than days, before any identity-verification delay.

### Gaps
- No primary source found for actual processing time under Motus. The commonly quoted "20 to 25 business days" was not verified.
- Whether the $300 fee or MC numbering changed under Motus: not confirmed.
- 2026 UCR fee for brokers: not found.

## 2. Can a non-US resident own and run one, and what are the obstacles?

### Takeaway
Probably yes legally: a bond vendor's reading is that the statute and bond rule have no citizenship or residency test. The practical barriers are identity proofing (acceptance of European passports is **unresolved**), bond underwriting without US credit history, and US banking and tax reporting.

### Cited Findings
- Neither 49 U.S.C. 13904 nor 49 CFR 387.307 contains a citizenship or residency test [V, single commercial source, not checked against the statute] — [BuySuretyBonds](https://buysuretybonds.com/learn/freight-broker-authority-non-us-applicants/)
- **Red flag:** the April 2026 FMCSA notice lists supporting ID for certain accepted forms as "a valid U.S., U.S. Territories, Mexican, or Canadian government-issued identification" (passport, driver's licence, etc.). European documents are not named [P] — [Federal Register](https://www.federalregister.gov/documents/2026/04/29/2026-08334/availability-of-motus-fmcsas-new-registration-system)
- Pointing the other way, the Motus identity flow has the applicant select the document's country and type, which may mean other countries work [P] — [Federal Register](https://www.federalregister.gov/documents/2026/04/29/2026-08334/availability-of-motus-fmcsas-new-registration-system)
- One guide says Login.gov, IDEMIA and FMCSA have published nothing specific on foreign passports [V] — [Freight/Signal](https://freightsignal.ai/motus/guide/)
- In-person enrolment centres are listed only in the US and its territories [V] — [DOT Motus Compliance](https://dotmotuscompliance.com/fmcsa-identity-verification-enrollment-centers-complete-2026-directory-what-to-do-if-youre-stuck/)
- FMCSA's notice says some recent fraud may be perpetrated by foreign actors, so scrutiny of foreign applicants is plausible [P for the statement] — [Federal Register](https://www.federalregister.gov/documents/2026/04/29/2026-08334/availability-of-motus-fmcsas-new-registration-system)
- Bond underwriting relies on US credit history. Workarounds are cash collateral, a letter of credit, a US co-signer, or a funded $75,000 trust [V] — [BuySuretyBonds](https://buysuretybonds.com/learn/freight-broker-authority-non-us-applicants/)
- EIN is described as the first practical bottleneck for applicants without a US address; a missing owner ITIN does not block it [V] — [BuySuretyBonds](https://buysuretybonds.com/learn/freight-broker-authority-non-us-applicants/)
- Failure to file a complete Form 5472 (which covers foreign-owned US disregarded entities) carries a $25,000 penalty, plus $25,000 per further 30-day period starting 90 days after IRS notice [P] — [IRS Form 5472 instructions](https://www.irs.gov/instructions/i5472)

### Inferences
- Worst-case capital for a foreign founder is about $75,000 locked in a trust or collateral, versus roughly $900 to $7,500 a year in premium for someone with US credit. This is likely the largest US-specific disadvantage.
- Before spending on an LLC, get two written answers: FMCSA (1-800-832-5660) on European passports in Motus, and at least two sureties on collateral for a non-US indemnitor.
- A US partner as co-owner/indemnitor could address credit, though identity-proofing rules for multi-owner companies were not checked.

### Gaps
- No first-hand case found of a Europe-based founder completing Motus.
- US bank or fintech acceptance of foreign-owned brokerages: no reliable source found.
- Tax treatment of brokerage income earned from Europe (effectively connected income, permanent establishment, treaty): not found; needs a tax adviser.
- Visa position: not researched. Working physically in the US is a separate question from owning a company.

## 3. What do bonds, load boards, TMS, insurance and factoring cost?

### Takeaway
Published licensing and software costs are low (a few thousand dollars in year one with good US credit). Insurance after Montgomery and working capital are the real unknowns.

### Cited Findings
| Item | Cost | Source |
|---|---|---|
| Authority fee | $300 one-off | [FMCSA OP-1](https://www.fmcsa.dot.gov/sites/fmcsa.dot.gov/files/2025-09/OP-1%20Form.pdf) [P] |
| BOC-3 | $50 to $200 | [BuySuretyBonds](https://buysuretybonds.com/learn/freight-broker-authority-non-us-applicants/) [V] |
| BMC-84 bond | Vendor ranges conflict: about 1% to 10% or 0.75% to 12% of $75,000 a year (about $560 to $9,000). By credit: 700+ $900 to $1,500; 650 to 700 $1,500 to $2,500; 600 to 650 $2,500 to $4,000; under 600 $4,000+, often with collateral | [FreightFigures](https://www.freightfigures.com/articles/freight-broker-bond-bmc-84-fmcsa-2026), [Keelway](https://www.keelway.com/tools/freight-broker-bond-calculator), [Freight Frameworks](https://www.freightframeworks.com/guides/freight-broker-bond) [V; the extract did not tie each range to one page] |
| DAT One, broker | Express about $159/mo; Select $299 to $319/mo; Office $449/mo (Aug 2026) | [FreightWaves Checkpoint](https://www.freightwaves.com/checkpoint/load-boards-freight-brokers/) [S], [UltraShip](https://ultraship.ai/blogs/load-boards-for-freight-brokers) [V] |
| Truckstop, broker | $109 / $239 / $369 per user/mo | [FreightWaves Checkpoint](https://www.freightwaves.com/checkpoint/load-boards-freight-brokers/) [S] |
| AscendTMS | $69 / $119 / $149 per user/mo | [Freightvero](https://www.freightvero.com/guides/tms-pricing-freight-brokers/) [V] |
| ITS Dispatch | $75/mo, unlimited users | [Freightvero](https://www.freightvero.com/guides/tms-pricing-freight-brokers/) [V] |
| Aljex / Tai / Rose Rocket | from $699 / $995 / $2,080 per month | [Freightvero](https://www.freightvero.com/guides/tms-pricing-freight-brokers/), [Haulan](https://haulan.com/blog/best-tms-for-freight-brokers-2026-prices-compared/) [V; the extract did not tie each price to one page] |
| Factoring | 1% to 5% of invoice. Figures are from carrier-side guides, not broker-specific | [HaulNumbers](https://www.haulnumbers.com/freight-factoring-rates) [V] |
| Quick pay (fee a carrier pays the broker for early payment) | about 1.5% to 3% | [SmallFleetHQ](https://smallfleethq.com/factoring/quick-pay) [V] |

- Insurance: wholesale broker RPS said in Sept 2026 that Montgomery is creating a "capacity issue" for contingent liability cover [S] — [The Insurer](https://www.theinsurer.com/e-and-s/news/montgomery-ruling-creating-capacity-issue-for-freight-broker-contingent-2026-09-17/)
- The BMC-84 bond does not replace contingent auto, cargo, professional or excess liability cover [V] — [ArkTMS](https://arktms.com/blog/freight-broker-insurance-premiums-renewal-playbook-2026)

### Inferences
- Minimum software stack (DAT Express plus AscendTMS Basic, one user) is about $228/month, about $2,736/year.
- Year-one fixed cost for licensing, bond and software with strong US credit: roughly $4,000 to $5,000, **excluding** insurance, legal, entity, UCR, vetting tools, working capital and pay. (300 + 50 to 200 + 900 to 1,500 + 2,736.)
- Factoring at 2% to 3% of invoice consumes about 20% to 30% of gross profit when gross margin is 10%.

### Gaps
- No reliable 2026 dollar figure for small-broker contingent auto/cargo premiums. Get quotes.
- Standalone prices for Highway or RMIS carrier vetting: not found.
- Any minimum authority age for new brokers on DAT or Truckstop: not found.

## 4. What are typical margins, payment terms and working capital needs?

### Takeaway
Gross margin is typically 10% to 18% of the shipper invoice, but net is low single digits. Small brokers can lose money per load at average margins, and growth consumes cash because carriers are usually paid before shippers pay.

### Cited Findings
- TIA survey average gross margin, Q2 2026: 17.8%, down 120 bps year on year [S] — [Supply Chain 24/7](https://www.supplychain247.com/article/tia_report_signals_continued_recovery_in_freight_brokerage_market)
- RXO, Q3 2026: brokerage gross margin 12.6% (13.5% a year earlier); truck brokerage revenue $1,433M and gross margin $180M; company-wide adjusted EBITDA margin 2.7% [P] — [RXO 8-K, Oct 29, 2026](https://www.sec.gov/Archives/edgar/data/1929561/000192956126000046/rxo2026q3pressrelease.htm)
- National median brokerage margin dips to about 12% in December (late-2025 analysis) [S/V] — [Triumph](https://triumph.io/blog/broker/december-margin-dip-and-2026-trucking-reset/)
- FreightWaves small-broker model (about Jan 2026): average revenue per load $1,912, gross margin $189, break-even about $210 to $215 per load including financing; shippers pay in 40 days, carriers are paid in 30 [S, a model rather than survey data] — [FreightWaves](https://www.freightwaves.com/news/how-are-freight-brokers-staying-afloat)
- Net margin estimates: 2% to 6%, or 3% to 8%, of gross revenue [V, conflicting, no audited basis] — [Idea Crystal](https://ideacrystal.com/en/is-it-profitable/freight-brokerage), [Truckernavi](https://truckernavi.com/blog/freight-broker-income-2026-en)

### Inferences
- In the FreightWaves model the average small broker **loses about $21 to $26 per load** ($189 minus $210 to $215).
- Illustrative working capital at 20 loads/week, $1,912 per load, $189 margin: carrier cost is about $4,923/day. A 10-day gap (carriers day 30, shippers day 40) ties up about $49,000. Paying carriers on day 2 with shippers on day 45 ties up about $212,000. Own calculation.
- One unpaid $1,912 invoice (carrier cost $1,723) wipes out the gross profit of about 9 other loads.
- AI can lower labour cost per load. It does not remove credit risk, float, fraud or liability.

### Gaps
- TIA Q3 2026 margin and 2026 figures for brokers under $16M revenue: not found. An older TIA article gives 1.2% for that group but is about five years old; do not use it as current.
- No audited net margin for small private brokerages.

## 5. What does the freight agent model offer?

### Takeaway
An agent sells and covers freight under another broker's authority, bond, billing and credit, typically keeping 50% to 70% of gross profit. It is the cheapest entry route, but I found **no program that publicly confirms it accepts agents based in Europe**.

### Cited Findings
- Matson Logistics advertises 60% to 70% splits for qualified agents [S, company page] — [Matson](https://www.matson.com/logistics/about-us/agent-services.html)
- One Logistics Network advertises up to 70%, lists 2+ years of experience, and says agents keep their book if they leave [company page] — [OLN](https://onelogisticsnetwork.com/agents/)
- General range is 50/50 to 70/30 in the agent's favour; the broker's share covers back office, carrier pay, technology and authority [V] — [Climb the Ladder](https://climbtheladder.com/how-do-freight-brokers-get-paid-commissions-margins/)
- GlobalTranz says prior freight experience and an existing book are not required for eligible candidates with sales experience [company page] — [GlobalTranz Agents](https://www.globaltranzagents.com/)
- New Realm describes its agents as remote "across the US" [company page] — [New Realm](https://newrealmllc.com/agents/)
- Landstar, fiscal 2025: 457 agents each generated over $1M, about 95% of revenue; 77 generated over $10M; agent commissions were $387.4M, 8.2% of revenue; variable contribution was $668.0M, 14.1% of revenue [P] — [Landstar 10-K FY2025](https://www.sec.gov/Archives/edgar/data/853816/000119312526064756/d66072d10k.htm)

### Inferences
- Landstar agents collectively received about 58% of the pre-commission margin ($387.4M / $668.0M), consistent with advertised 50% to 70% splits. This is only approximate because variable contribution is not identical to the commission base.
- At $189 gross profit per load, a 60% to 70% split pays about $113 to $132 per load, without buying a bond or funding float. About 38 to 44 loads a month gives $5,000 before tax.
- Best low-cost US test: email agent programs asking whether they contract with a Europe-based person or company, what tax form they need, who bears bad debt, and whether AI calling and data tools are allowed.

### Gaps
- Overseas eligibility, W-8BEN handling and minimum volume rules: not found.
- How bad debt is shared with agents: not found.
- The legal line between a "bona fide agent" and an unlicensed broker (49 CFR 371.2) was not verified.

## 6. What are 2026 market, failure, fraud and liability conditions?

### Takeaway
Late 2026 is a sharply tighter market than 2025: spot rates are over 40% higher year on year, which squeezes brokers on fixed contract prices but rewards those who can find trucks. Liability risk rose materially when the Supreme Court ruled 9-0 against brokers on May 14, 2026.

### Cited Findings
**Montgomery v. Caribe Transport II, No. 24-1238**
- Decided May 14, 2026, unanimous, opinion by Justice Barrett. Federal law (FAAAA) does not preempt state negligent-hiring claims against brokers, because the safety exception applies. Reversed and remanded [P] — [Supreme Court opinion](https://www.supremecourt.gov/opinions/25pdf/24-1238_1b7d.pdf), [Cornell LII](https://www.law.cornell.edu/supremecourt/text/24-1238)
- Kavanaugh, joined by Alito, concurred: brokers who act reasonably and choose reputable carriers "should be able to successfully defend"; any change is for Congress [P] — [Supreme Court opinion](https://www.supremecourt.gov/opinions/25pdf/24-1238_1b7d.pdf)
- The decision does not define what reasonable carrier vetting is [S] — [DLA Piper, May 18, 2026](https://www.dlapiper.com/en-us/insights/publications/2026/05/supreme-court-rules-freight-brokers-can-be-held-liable-under-state-negligence-law)
- It does not automatically establish liability, causation or damages [S] — [WTW](https://www.wtwco.com/en-us/insights/2026/11/transportation-liability-trends-what-logistics-shipping-and-supply-chain-companies-need-to-know)

**Market**
- DAT, Nov 2026: van spot $3.05/mile vs contract $3.25; all three equipment types were 43% to 46% above Nov 2025; reefer spot $3.64 exceeded reefer contract $3.59 [S; extract did not identify which page held the monthly figures] — [Gain Consulting](https://www.gain.consulting/post/truckload-spot-rates-just-posted-their-biggest-thanksgiving-week-jump-since-at-least-2016), [TheTrucker](https://www.thetrucker.com/trucking-news/business/dat-van-spot-rates-hit-3-11-as-truck-availability-climbs-9)
- Van spot reached $3.23/mile for Nov 28 to Dec 4, 2026 [S] — [AJOT/DAT](https://ajot.com/news/dat-spot-truckload-data-for-nov-28-dec-4-2026-week-49)
- RXO's spot mix was 51% of truckload volume in Q3 2026 vs 29% a year earlier; gross profit per load rose 31% sequentially [P] — [RXO 8-K](https://www.sec.gov/Archives/edgar/data/1929561/000192956126000046/rxo2026q3pressrelease.htm)
- C.H. Robinson agreed on Oct 5, 2026 to buy RXO for an implied $5.8B, expected to close in H1 2027 [P] — [RXO Form 425](https://www.sec.gov/Archives/edgar/data/0001929561/000119312526436303/d187812d425.htm)

**Entries and exits**
- Active US brokers: about 25,000 to 27,000 in autumn 2026 (25,081 in Oct; 26,990 on Nov 15). Third-party counts of FMCSA data with differing definitions [V] — [Transportli](https://transportli.com/blog/how-many-freight-brokers-lose-their-authority/), [Draylo](https://draylo.us/data/freight-brokers)
- May 2025 to Apr 2026: 4,805 broker authorities revoked vs 4,605 entering, net about minus 200 [V] — [SureLoadr](https://www.sureloadr.com/freight-broker-health-index)
- R&R, AGX Freight and Helix Logistics shut down around the turn of 2025/26, leaving hundreds of carriers unpaid and tens of millions in debts [S] — [Overdrive](https://www.overdriveonline.com/business/article/15817227/hundreds-of-carriers-unpaid-after-big-brokers-rr-agx-freight-helix-logistics-shutter)

**Fraud**
- CargoNet, Q3 2026: fictitious pickups were about 1 in 4 US/Canada cargo thefts, up from 18% a year earlier; average stolen-load value was up 72% year to date to $448,456 [V, secondary; primary not found] — [Sheer Logistics](https://sheerlogistics.com/blog/cargo-theft-trends-and-stats/) (attribution to this page is probable, not confirmed)
- CargoNet, Q2 2026: incidents fell 26% year on year but losses more than doubled to about $304.6M [V] — [SecuraHaul](https://securahaul.com/blog/cargo-theft-2026-strategic-theft-carriers)
- FBI estimate: nearly $725M in cargo theft losses in 2025, up 60% on 2024 [V reporting FBI] — [Sheer Logistics](https://sheerlogistics.com/blog/cargo-theft-trends-and-stats/) (page attribution probable)

### Inferences
- About 4,800 revocations against a base near 25,000 implies annual churn near 19%. Not all revocations are failures; some are lapses, reinstatements or voluntary exits.
- Carrier vetting is now both a legal defence and an insurance requirement. Automated, **logged** vetting is a stronger AI use case than generic load matching.
- A new, foreign-run broker with no track record will probably face trust friction from carriers, factors and shippers. Reasoned judgement, not sourced.
- Compared with Europe, the US offers one large load-board market but adds the bond, tort exposure, identity proofing and night-shift hours (Central European time is 6 hours ahead of US Eastern). European requirements are outside this file's scope.

### Gaps
- No Oct to Dec 2026 count of broker failures. Revocation data lags by about 6 months.
- No official statistic isolating double brokering losses in 2026.
- No reported post-Montgomery verdict against a small broker was found.
