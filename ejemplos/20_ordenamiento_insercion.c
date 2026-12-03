// Ordenamiento por inserción: pide cuántos números son, luego cada datos[i]
// en su propia línea, y muestra cómo se va acomodando cada elemento.
// Demuestra: leer el tamaño del arreglo, llenar datos[i] con scanf en un for,
// un while que recorre el arreglo hacia atrás moviendo elementos.
// Entrada de ejemplo: la del archivo 20_ordenamiento_insercion.entrada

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

void insercion(int v[], int n) {
  int i;
  for (i = 1; i < n; i++) {
    int actual = v[i];
    int j = i - 1;
    while (j >= 0 && v[j] > actual) {   // recorre a la derecha los mayores
      v[j + 1] = v[j];
      j--;
    }
    v[j + 1] = actual;
    printf("  inserto %d: ", actual);
    mostrar(v, n);
  }
}

int main() {
  int datos[100];
  int n = leer_datos(datos);
  if (n == 0) return 0;

  printf("\nOriginal:  ");
  mostrar(datos, n);
  insercion(datos, n);
  printf("Ordenado:  ");
  mostrar(datos, n);
  return 0;
}
