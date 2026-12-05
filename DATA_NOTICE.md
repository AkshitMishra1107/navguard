# Data use

The MIT licence applies to this project's code, documentation and deliberately
synthetic fixtures. It does not grant rights to AMFI content.

The separately labelled Treasury operations feed uses the official U.S.
Treasury Fiscal Data SLGS demand-deposit-rate dataset. Treasury's
[reuse terms](https://fiscaldata.treasury.gov/about-us/) permit copying,
adaptation and redistribution for commercial and non-commercial use. It is
interest-rate data, not AMFI NAV data. Its raw API responses may be retained in
time-limited public workflow artifacts; exact rates and sanitized receipts are
published on its operations page. See [daily operations](docs/treasury-operations.md).

AMFI's [Terms of Use](https://www.amfiindia.com/terms-of-use), reviewed on
28 November 2026, limit use to personal, non-commercial use and restrict storage,
publication and derivative works. Public availability is not a redistribution
licence. Obtain appropriate permission before retaining a significant portion,
operating a persistent live archive or distributing real NAV series or excerpts.
This project does not represent that those permissions have been obtained.

The default demo generates fictional fund houses, scheme identifiers and NAVs.
They are test data, not observations of AMFI or any fund house. Live capture is
an explicit CLI operation; downloaded data, databases and exports are ignored
by Git. The static site's live mode publishes metadata and aggregate controls
only, never NAV histories. Review permission for derived aggregates before
publishing a live site. No real-data samples are committed.

Source links: [NAV downloads](https://www.amfiindia.com/net-asset-value/nav-download)
and [complete report](https://portal.amfiindia.com/spages/NAVAll.txt).

Every analytics output is informational, is not investment advice, and excludes
taxes, exit loads and benchmarks. No upstream issue is attributed to a fund
house without independent verification. BCBS 239 provides design inspiration;
NAVGuard does not claim regulatory compliance.
