#include <stdio.h>

// Calculadora con menú, adaptada a lo que entiende el compilador:
//   - sin double: todo es int y la división muestra 2 decimales con centésimas
//   - sin do-while ni switch: un while y una cadena de if / else if
//   - una respuesta por línea: después de cada lectura se descarta el resto
//     de la línea, y si se escribe algo que no es un número se avisa y se
//     vuelve a preguntar (en C, ese texto se quedaría trabado en la entrada)
//   - Ctrl+Z (fin de la entrada) termina el programa

// Descarta lo que quede en la línea actual, hasta el Enter.
// Devuelve 0 si la entrada se terminó.
int limpiar_linea() {
    char c = ' ';
    while (scanf("%c", &c) == 1) {
        if (c == '\n') return 1;
    }
    return 0;
}

// Imprime a / b con dos decimales, como "%.2f"
void imprimir_division(int a, int b) {
    if (a > 21474836 || a < -21474836) {   // a * 100 no cabría en un int
        printf("%d (resto %d)", a / b, a % b);
        return;
    }
    int c = a * 100 / b;                   // 7 / 2 -> 350 centésimas
    if (c < 0) {
        printf("-");
        c = -c;
    }
    printf("%d.", c / 100);
    if (c % 100 < 10) printf("0");         // no hay %02d: el cero se pone a mano
    printf("%d", c % 100);
}

int main(void) {
    int opcion = -1;
    int a = 0;
    int b = 0;
    int leidos;

    while (opcion != 0) {
        printf("\n=== CALCULADORA ===\n");
        printf("1. Suma\n");
        printf("2. Resta\n");
        printf("3. Multiplicacion\n");
        printf("4. Division\n");
        printf("0. Salir\n");
        printf("Elige una opcion: ");

        leidos = scanf("%d", &opcion);
        if (leidos == -1) break;                 // Ctrl+Z: se acabó la entrada
        if (!limpiar_linea() && leidos == 0) break;
        if (leidos == 0) {
            printf("Entrada no valida, escribe un numero.\n");
            opcion = -1;
            continue;
        }

        if (opcion == 0) break;

        if (opcion < 1 || opcion > 4) {
            printf("Opcion no valida.\n");
            continue;
        }

        printf("Ingresa dos numeros (ej. 8 2): ");
        leidos = scanf("%d %d", &a, &b);
        if (leidos == -1) break;
        if (!limpiar_linea() && leidos < 2) break;
        if (leidos < 2) {
            printf("Entrada no valida, escribe dos numeros separados por un espacio.\n");
            continue;
        }

        if (opcion == 1) {
            printf("Resultado: %d\n", a + b);
        } else if (opcion == 2) {
            printf("Resultado: %d\n", a - b);
        } else if (opcion == 3) {
            printf("Resultado: %d\n", a * b);
        } else {
            if (b == 0) {
                printf("Error: no se puede dividir entre cero.\n");
            } else {
                printf("Resultado: ");
                imprimir_division(a, b);
                printf("\n");
            }
        }
    }

    printf("Hasta luego!\n");
    return 0;
}
