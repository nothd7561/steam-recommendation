# Feam: a Steam game recommender

Type in a game and it gives you 10 others that feel like it. It uses data from Steam (descriptions, tags, genres) and isn't connected to your Steam account, so the recommendations aren't based on your history.

## Why I built it

Steam's recommendations mostly come from your account history and raw popularity numbers. They can't measure how a game *feels*, and they lean toward popular games, so lesser-known games get buried. I wanted something that recommends based on what a game is like. I haven't measured how often it surfaces lesser-known games, so I'm not claiming that yet.

## How it works

1. **Collect:** pulls game data from the Steam store and SteamSpy.
2. **Store and clean:** puts everything in a database and cleans it (HTML stripped from descriptions, tag synonyms merged, missing values kept as missing).
3. **Features:** three separate pieces per game: description text (TF-IDF), user tags, and genres/categories.
4. **Similarity:** cosine similarity between games for each piece, then the average of the pieces that both games have data for (equal weights). The top 10 most similar games are the recommendations.

## How I evaluated it

- **Rubric (written before grading):** for each recommendation, I graded it against the game that was typed in (the "seed") as 2 = same feel, 1 = partly similar, 0 = no. A game matches on a trait if it falls in the same bucket for color/mood, gameplay, design, and atmosphere. A 2 needs 3 or more matches, including gameplay.
- **Seeds:** 30 total. Dev set = 6 games I picked + 4 random (10). Test set = 20 random games, graded once at the end. The random draw was fixed (seed 42) from games with 50+ reviews.
- **Comparisons:** for each seed I pooled the top 10 from every method (V1, tags only, popularity, and on dev also random, text only, attributes only), shuffled them, and hid which method produced which game. Then I graded each one by hand: 515 dev gradings and 523 test gradings (1,038 in total, one grade per seed and game pair).
- **Metrics:** hit rate (did the top 10 have at least one 2?), MRR (how high the first 2 was), and precision@10 (how many of the 10 were 2s).
- **Tuning:** I tried two other weightings on the dev set. Neither was clearly better, so I kept equal weights, froze the method, and then ran the test set once.

## Results (20 test seeds)

| Method | Hit rate | MRR | Precision@10 |
| --- | --- | --- | --- |
| V1 (combined) | 0.90 (se 0.069) | 0.597 (0.090) | 0.260 (0.047) |
| Tags only | 0.90 (0.069) | 0.537 (0.091) | 0.250 (0.042) |
| Popularity | 0.25 (0.099) | 0.071 (0.029) | 0.025 (0.010) |

(Strict: only grade 2 counts. se = standard error.)

- V1's top 10 had at least one "same feel" game for 18 of 20 seeds. With only 20 seeds, the 95% range is roughly 0.70 to 0.97.
- V1 beat popularity clearly: better on 13 seeds, tied on 7, worse on 0.
- V1 and tags only were basically the same: better on 1, tied on 18, worse on 1.
- On average, about 2.6 of V1's 10 recommendations were graded "same feel" and about 6.2 were at least partly similar.

## What I found

- Tags carry most of the signal. Description text alone and genres alone were as weak as popularity on my dev seeds (hit rate 0.4 each).
- Blending helped on two dev games with no tags (the genre piece gave it something to work with). But for games that have tags, the genre piece sometimes pushed good matches down the list. I didn't test a fix for that.

## Limitations

- I was the only grader, so my opinion shaped the grades. I graded blind to which method made each recommendation, but I can't rule out my own bias.
- 20 test seeds is small, so the error bars are wide.
- Only 1,057 games are in the pool. SteamSpy kept overloading its connection and the pages it returned were partial and changed from day to day, so the pool leans toward older, more popular games. The results describe recommendations within this pool, not all of Steam.
- The features only see text, tags, and genres, so they can't see art style. Games that play alike but look different are harder for it.
- The no-tags result rests on only two dev games.

## What's next

Review-text embeddings, screenshot embeddings (for art style), using genres only as a fallback for games with no tags, and a bigger game pool.