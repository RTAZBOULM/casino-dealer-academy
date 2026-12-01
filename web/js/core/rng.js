// Générateur pseudo-aléatoire initialisable (mulberry32), avec les mêmes
// helpers que random.Random de Python : randint, choice, shuffle, sample...

export class Rng {
  constructor(seed) {
    if (seed === undefined || seed === null) {
      seed = (Math.random() * 2 ** 32) >>> 0;
    }
    this.state = seed >>> 0;
  }

  /** Nombre dans [0, 1). */
  random() {
    let t = (this.state = (this.state + 0x6d2b79f5) >>> 0);
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  }

  /** Entier dans [a, b], bornes comprises. */
  randint(a, b) {
    return a + Math.floor(this.random() * (b - a + 1));
  }

  /** randrange(n) -> [0, n) ; randrange(a, b) -> [a, b). */
  randrange(a, b) {
    if (b === undefined) return Math.floor(this.random() * a);
    return a + Math.floor(this.random() * (b - a));
  }

  choice(arr) {
    if (!arr.length) throw new Error("choice sur une liste vide");
    return arr[Math.floor(this.random() * arr.length)];
  }

  /** Mélange sur place (Fisher-Yates) et renvoie le tableau. */
  shuffle(arr) {
    for (let i = arr.length - 1; i > 0; i--) {
      const j = Math.floor(this.random() * (i + 1));
      [arr[i], arr[j]] = [arr[j], arr[i]];
    }
    return arr;
  }

  /** k éléments distincts tirés de arr. */
  sample(arr, k) {
    const copy = arr.slice();
    this.shuffle(copy);
    return copy.slice(0, k);
  }
}

export const defaultRng = () => new Rng();
