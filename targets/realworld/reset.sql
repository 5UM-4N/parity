-- Resets a RealWorld DB to one fixed starting state. Run before every replayed session
-- so old and new start from identical data (same rows, same ids, same timestamps).
TRUNCATE "Comment", "_ArticleToTag", "_UserFavorites", "_UserFollows", "Article", "Tag", "User"
  RESTART IDENTITY CASCADE;

-- Demo users: their articles are visible to everyone. Password for all: demo-password
INSERT INTO "User" (id, email, username, password, bio, image, demo) VALUES
  (1, 'ada@demo.io',   'ada',   '$2a$10$TSExcjTfplT.9LlWP.3EBu1nF4BylB3rTamjr.Qn56YtuUWCG6ANO', 'Writes about engines', NULL, true),
  (2, 'grace@demo.io', 'grace', '$2a$10$TSExcjTfplT.9LlWP.3EBu1nF4BylB3rTamjr.Qn56YtuUWCG6ANO', NULL, 'https://api.realworld.io/images/demo-avatar.png', true),
  (3, 'linus@demo.io', 'linus', '$2a$10$TSExcjTfplT.9LlWP.3EBu1nF4BylB3rTamjr.Qn56YtuUWCG6ANO', 'Kernel things', 'https://api.realworld.io/images/smiley-cyrus.jpeg', true);

INSERT INTO "Tag" (id, name) VALUES (1, 'engines'), (2, 'compilers'), (3, 'linux'), (4, 'history'), (5, 'testing');

INSERT INTO "Article" (id, slug, title, description, body, "createdAt", "updatedAt", "authorId") VALUES
  (1, 'Analytical-Engine-notes-1', 'Analytical Engine notes', 'Note G', 'The engine weaves algebraic patterns.', '2024-01-01 10:00:00', '2024-01-01 10:00:00', 1),
  (2, 'On-loops-1',                'On loops',                'Repetition', 'A cycle of operations.',              '2024-01-02 10:00:00', '2024-01-03 09:00:00', 1),
  (3, 'Compilers-for-everyone-2',  'Compilers for everyone',  'A-0',        'Write programs in words.',            '2024-01-03 10:00:00', '2024-01-03 10:00:00', 2),
  (4, 'Finding-the-first-bug-2',   'Finding the first bug',   'A moth',     'It was a real bug.',                  '2024-01-04 10:00:00', '2024-01-04 10:00:00', 2),
  (5, 'Just-a-hobby-3',            'Just a hobby',            'Won''t be big', 'Free operating system.',           '2024-01-05 10:00:00', '2024-01-05 10:00:00', 3),
  (6, 'Patches-welcome-3',         'Patches welcome',         'Review',     'Show me the code.',                   '2024-01-06 10:00:00', '2024-01-06 10:00:00', 3);

INSERT INTO "_ArticleToTag" ("A", "B") VALUES
  (1, 1), (1, 4), (2, 1), (3, 2), (3, 4), (4, 4), (4, 5), (5, 3), (6, 3), (6, 5);

INSERT INTO "Comment" (id, body, "createdAt", "updatedAt", "articleId", "authorId") VALUES
  (1, 'Beautiful idea.',  '2024-01-02 12:00:00', '2024-01-02 12:00:00', 1, 2),
  (2, 'Agreed.',          '2024-01-02 13:00:00', '2024-01-02 13:00:00', 1, 3),
  (3, 'Great find.',      '2024-01-05 08:00:00', '2024-01-05 08:00:00', 4, 1);

INSERT INTO "_UserFavorites" ("A", "B") VALUES (1, 2), (1, 3), (3, 1);  -- (article, user)

INSERT INTO "_UserFollows" ("A", "B") VALUES (1, 3);  -- (followed, follower): linus follows ada

SELECT setval('"User_id_seq"', 3), setval('"Tag_id_seq"', 5),
       setval('"Article_id_seq"', 6), setval('"Comment_id_seq"', 3);

-- Fresh stats so both DBs pick the same query plan (Prisma's tag order has no tie-break).
ANALYZE "User", "Tag", "Article", "_ArticleToTag";
