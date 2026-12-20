import type { Film } from '../types'

/**
 * Placeholder catalog for building the UI before the API exists.
 * Tone values and colors are design placeholders, not model output.
 * Replace with data from FastAPI at milestone 9.
 */
const film = (
  id: string,
  title: string,
  year: number,
  runtime: string,
  genres: string[],
  tone: number,
  color: string,
  blurb: string,
): Film => ({ id, title, year, runtime, genres, tone, color, blurb })

export const catalog: Film[] = [
  film('iron-man', 'Iron Man', 2008, '2h 6m', ['Action', 'Sci-fi'], 0.34, '#4a110f',
    'An arms engineer is taken captive, builds a suit of armor to break out, and then has to decide what to do with it.'),
  film('gotg', 'Guardians of the Galaxy', 2014, '2h 1m', ['Sci-fi', 'Comedy'], 0.22, '#1f3a5f',
    'A small-time thief ends up leading a crew of misfits across the galaxy, mostly by accident.'),
  film('thor-ragnarok', 'Thor: Ragnarok', 2017, '2h 10m', ['Action', 'Comedy'], 0.2, '#3f2560',
    'Thor loses his hammer, his hair and his home, then has to win a gladiator fight to get back.'),
  film('black-panther', 'Black Panther', 2018, '2h 14m', ['Action'], 0.55, '#2a2340',
    "A new king faces a challenger who wants to change everything his country stands for."),
  film('ant-man', 'Ant-Man', 2015, '1h 57m', ['Comedy', 'Heist'], 0.18, '#24402f',
    'An ex-con gets a suit that shrinks him to the size of an ant and one job he cannot refuse.'),
  film('logan', 'Logan', 2017, '2h 17m', ['Drama', 'Action'], 0.9, '#4a3b2a',
    'An aging Wolverine hides near the border until a young girl with his powers needs him.'),
  film('spider-man-homecoming', 'Spider-Man: Homecoming', 2017, '2h 13m', ['Action', 'Comedy'], 0.24, '#183870',
    'A high schooler tries to prove he is ready for the big leagues while still finishing homework.'),
  film('doctor-strange', 'Doctor Strange', 2016, '1h 55m', ['Fantasy', 'Action'], 0.45, '#5a3a1a',
    'A surgeon loses the use of his hands and finds something stranger than medicine.'),
  film('winter-soldier', 'The Winter Soldier', 2014, '2h 16m', ['Thriller', 'Action'], 0.65, '#263445',
    'Captain America finds out the agency he works for is not what it seems.'),
  film('deadpool', 'Deadpool', 2016, '1h 48m', ['Comedy', 'Action'], 0.4, '#521212',
    'A mercenary with a fast mouth and a healing factor goes after the man who ruined his face.'),
  film('infinity-war', 'Infinity War', 2018, '2h 29m', ['Action', 'Epic'], 0.75, '#3a1d2a',
    'Every hero so far tries to stop one Titan from collecting six stones.'),
  film('eternals', 'Eternals', 2021, '2h 36m', ['Epic', 'Drama'], 0.7, '#3c3f44',
    'Immortal beings who have lived on Earth for thousands of years regroup for one last threat.'),
  film('gotg-2', 'Guardians Vol. 2', 2017, '2h 16m', ['Sci-fi', 'Comedy'], 0.3, '#1d4a52',
    "The crew meets Peter's father, and he is a planet."),
  film('iron-man-3', 'Iron Man 3', 2013, '2h 10m', ['Action'], 0.38, '#5c1f14',
    'Tony Stark, short on sleep and suits, faces an enemy who takes his home apart.'),
  film('ant-man-wasp', 'Ant-Man and the Wasp', 2018, '1h 58m', ['Comedy', 'Action'], 0.2, '#3b2020',
    'Scott Lang, on house arrest, gets pulled into one more shrinking job.'),
  film('captain-marvel', 'Captain Marvel', 2019, '2h 3m', ['Action', 'Sci-fi'], 0.35, '#3a2a14',
    'A pilot with no memory of her past lands in 1995 in the middle of a galactic war.'),
  film('civil-war', 'Civil War', 2016, '2h 27m', ['Action'], 0.6, '#1f2f3f',
    'A new law splits the Avengers into two sides.'),
  film('black-widow', 'Black Widow', 2021, '2h 14m', ['Spy', 'Action'], 0.6, '#2a2a2e',
    'Natasha goes back to the people who trained her, and to the family she left.'),
]

export const filmsById: Record<string, Film> = Object.fromEntries(catalog.map((f) => [f.id, f]))
