select * from {{ ref('mart_category_leaderboard') }}
where trust_score < 80 or trust_band = 'Low' or trust_score is null
