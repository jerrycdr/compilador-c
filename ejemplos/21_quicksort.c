// Quicksort: pide cuántos números son, luego cada datos[i] en su propia
// línea, y los ordena de menor a mayor o de mayor a menor.
// Demuestra: leer el tamaño del arreglo, llenar datos[i] con scanf en un for,
// recursión que divide el arreglo alrededor de un pivote.
// Entrada de ejemplo: la del archivo 21_quicksort.entrada

int numero = 0;   // el último número que leyó leer_numero()

// Descarta lo que quede en la línea actual, hasta el Enter.
// Devuelve 0 si la entrada se terminó.
int limpiar_linea() {
  char c = ' ';
  while (scanf("%c", &c) == 1) {
    if (c == '\n') return 1;
  }
  return 0;
}

// Lee un número en su propia línea y lo deja en `numero`.
// Si lo escrito no es un número, avisa y lo vuelve a pedir.
// Devuelve 0 si la entrada se terminó (Ctrl+Z).
int leer_numero() {
  int leidos;
  while (1) {
    leidos = scanf("%d", &numero);
    if (leidos == -1) return 0;
    if (!limpiar_linea() && leidos == 0) return 0;
    if (leidos == 1) return 1;
    printf("Entrada no valida, escribe un numero: ");
  }
  return 0;
}

// Pide el tamaño (1 a 100) y luego cada elemento. Devuelve cuántos leyó,
// o 0 si la entrada se terminó antes.
int leer_datos(int v[]) {
  int n;
  int i;
  printf("Cuantos numeros vas a ordenar? (1 a 100): ");
  while (1) {
    if (!leer_numero()) return 0;
    n = numero;
    if (n >= 1 && n <= 100) break;
    printf("Tiene que ser entre 1 y 100: ");
  }
  for (i = 0; i < n; i++) {
    printf("datos[%d] = ", i);
    if (!leer_numero()) return 0;
    v[i] = numero;
  }
  return n;
}

void mostrar(int v[], int n) {
  int i;
  printf("[");
  for (i = 0; i < n; i++) {
    if (i > 0) printf(", ");
    printf("%d", v[i]);
  }
  printf("]\n");
}

// 1 si a debe ir antes que b (ascendente si asc es 1, descendente si es 0)
int antes(int a, int b, int asc) {
  if (asc) return a < b;
  return a > b;
}

void intercambiar(int v[], int i, int j) {
  int tmp = v[i];
  v[i] = v[j];
  v[j] = tmp;
}

// Deja el pivote (el último) en su lugar final y devuelve su posición:
// los que van antes quedan a su izquierda y los demás a su derecha.
int particion(int v[], int izq, int der, int asc) {
  int pivote = v[der];
  int i = izq;
  int j;
  for (j = izq; j < der; j++) {
    if (antes(v[j], pivote, asc)) {
      intercambiar(v, i, j);
      i++;
    }
  }
  intercambiar(v, i, der);
  return i;
}

void quicksort(int v[], int izq, int der, int asc) {
  if (izq >= der) return;
  int p = particion(v, izq, der, asc);
  quicksort(v, izq, p - 1, asc);
  quicksort(v, p + 1, der, asc);
}

int main() {
  int datos[100];
  int n = leer_datos(datos);
  if (n == 0) return 0;

  int asc = -1;
  printf("Orden: 1 = menor a mayor, 0 = mayor a menor: ");
  while (asc != 0 && asc != 1) {
    if (!leer_numero()) return 0;
    asc = numero;
    if (asc != 0 && asc != 1) printf("Escribe 1 o 0: ");
  }

  printf("\nOriginal:  ");
  mostrar(datos, n);
  quicksort(datos, 0, n - 1, asc);
  printf("Ordenado:  ");
  mostrar(datos, n);
  return 0;
}
