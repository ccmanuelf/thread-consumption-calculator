# Guía de uso

Esta calculadora estima el hilo de coser de un estilo: por operación, por prenda y por orden, para cada hilo, con los conos a comprar. Busca una estimación muy buena y realista a partir de buenos valores por defecto, no una cifra exacta. Cada número muestra de dónde vino.

## Calcular un estilo

Abre **Calcular**. Escribe el nombre y la cantidad de la orden, y luego una fila por operación: su clase de puntada, el largo de la costura y su unidad, cuántas veces se cose en una prenda, y los hilos de aguja y de looper del catálogo. La densidad (puntadas por pulgada, o por cm) y el grosor de la tela son opcionales: un campo vacío usa el valor por defecto, y el resultado lo dice. Presiona **Calcular**. El resultado muestra la razón de cada operación (metros de hilo por metro de costura), su hilo neto dividido en aguja, looper y cubierta, y luego cada hilo por prenda y por orden, con el % de desperdicio de ese hilo sumado una sola vez, su peso y sus conos.

El ejemplo resuelto de abajo es una playera genérica con cuatro operaciones, con los ajustes por defecto (15% de desperdicio en cada hilo, conos de 5,000 m, hilo de aguja tex 27, hilo de looper tex 18). Se muestra en metros, la unidad en la que corre el cálculo.

```example
Cantidad de la orden: 1200
Operación: Unión de hombro; 514; 12 cm × 2; 12 SPI; 1 mm
Operación: Costura lateral; 514; 50 cm × 2; 12 SPI; 1 mm
Operación: Dobladillo inferior; 602; 100 cm × 1; 12 SPI; 1 mm
Operación: Pegar etiqueta; 301; 8 cm × 1; 12 SPI; 1 mm
Esperado neto por prenda: 44.1743 m
Esperado por prenda con desperdicio: 50.8005 m
Esperado hilo de aguja por prenda: 9.2210 m
Esperado hilo de looper por prenda: 41.5795 m
Esperado hilo de aguja por orden: 11065.22 m
Esperado hilo de looper por orden: 49895.38 m
Esperado conos de aguja a comprar: 3
Esperado conos de looper a comprar: 10
```

## De dónde sale cada razón

Cada costura toma su razón de uno de tres métodos. **Paramétrico**, el de por defecto, usa R = A + B × t / s, donde s es el largo de puntada según la densidad y t el grosor, con A y B por clase de puntada de la tabla del fabricante AMANN. **Tabla** usa la razón de Coats para la clase, publicada a 7 puntadas por cm; a cualquier otra densidad el resultado se marca como base distinta. **Medido** usa una razón que tú mediste, descrita en la sección siguiente. Una clase sin valor en la tabla elegida detiene el cálculo y nombra la clase y la tabla: nunca se toma prestado el valor de una clase vecina.

```example
Desperdicio: 10 %
Operación: Costura; 301; 100 in × 1; 10 SPI; 1 mm
Esperado razón: 2.6087
Esperado por prenda con desperdicio: 7.2886 m
```

```example
Operación: Costura; 301; 10 in × 1; 10 SPI; 1 mm; tabla
Esperado neto por prenda: 0.694 yd
```

## Razones medidas

Cuando mediste una costura, elige el método medido. Escribe la razón misma, o los largos de hilo que desenhebraste de una muestra de la costura, o los gramos que perdió cada cono mientras se cosía un largo conocido. Un valor medido pertenece solo a ese cálculo, y el resultado lo marca hasta que un PowerUser o Admin lo aprueba en la biblioteca; después cualquiera puede elegirlo por su nombre. Una razón obtenida pesando conos ya incluye el desperdicio, así que no se le suma ningún %, y su nota dice "by weighing". Las razones desenhebradas o escritas sí llevan el % de desperdicio del hilo.

En el ejemplo, de una muestra de 15 cm de una costura 401 salieron 19.5 cm de hilo de aguja y 62 cm de hilo de looper.

```example
Operación: Costura; 401; 100 cm × 1; 12 SPI; 1 mm; desenhebrado 15 cm: aguja 19.5 cm, looper 62 cm
Esperado neto por prenda: 5.43333 m
Esperado hilo de aguja por prenda: 1.495 m
Esperado por prenda con desperdicio: 6.24833 m
```

## Botones, presillas y otros eventos

Las operaciones por conteo, como botones, ojales y presillas, se cuentan en el producto, como en el muestrario. Agrega una fila de tipo **Evento**, elige el evento de la biblioteca de eventos y escribe cuántos hay en una prenda. Cada evento lleva un largo de hilo y su reparto entre hilo de aguja y de bobina. Todo valor inicial es una estimación y se marca como tal hasta que alguien lo verifica con una prueba de desenhebrado o una cifra del fabricante y un PowerUser o Admin actualiza la biblioteca. Seis presillas de pasador a 0.48 m cada una, mitad y mitad:

```example
Evento: belt_loop_bartack × 6
Esperado neto por prenda: 2.88 m
Esperado hilo de aguja por prenda: 1.656 m
Esperado por prenda con desperdicio: 3.312 m
```

## Marcas, fuentes y el rastro

Junto a cada valor el resultado muestra su fuente: default, entered, el nombre de una tabla, measured, mapped, derived o estimated. Aparece una marca cuando una densidad o un grosor quedan fuera del rango para el que se calibró la fórmula (4 a 6 puntadas por cm, y 1 mm, o 0.0394 in), cuando un valor de tabla se usa a otra densidad, cuando un valor es mapeado, derivado o estimado, y para un valor medido aún sin aprobar. Las marcas se listan por fila bajo el resultado y en cada exportación. Abre el rastro de una operación para seguir sus números paso a paso, del largo de puntada al hilo neto.

## Unidades

Los resultados se muestran en yardas y libras por defecto, y en metros y gramos con el interruptor métrico de la barra superior. El grosor se escribe en pulgadas por defecto, con cuatro decimales (1 mm es 0.0394 in), y en mm con el interruptor. Por dentro el cálculo corre en metros y milímetros y nunca redondea en el camino: solo se redondea lo que ves. Una marca compara un valor con su límite en la unidad en que lo escribiste, así que el 0.0394 in por defecto no se marca y 0.04 in sí.

## Resultados guardados y exportaciones

Cada cálculo se guarda tal cual, con sus entradas, sus resultados, la versión de ajustes que usó, los cambios de una corrida, quién lo hizo y cuándo, y la lista de ajustes distintos de los valores por defecto. Un resultado guardado nunca se edita: calcular de nuevo crea uno nuevo. Abre **Resultados guardados** para leer uno otra vez y exportarlo: CSV, XLSX y PDF para personas, y el archivo JSON de entrega para otras apps. Elige BOM (por prenda) o planeación de capacidad (por orden). Las exportaciones son copias del resultado guardado. Las de los usuarios de todos los días no llevan tarifas ni costos, y el archivo de entrega nunca lleva uno, lo exporte quien lo exporte.

## Ajustes y quién puede cambiarlos

**Ajustes** guarda los valores por defecto, el rango de calibración, las tablas de coeficientes, repartos y razones, los factores de puntadas de seguridad, el mapeo de máquinas especiales, la biblioteca de eventos, la biblioteca de mediciones y el catálogo de hilos (tex, color, largo de cono, % de desperdicio y precio de cono por hilo). Readers y Creators ven todos los ajustes salvo los precios, solo para leer. Solo un PowerUser o Admin cambia un ajuste, y cada cambio guardado crea una nueva versión de ajustes con quién y cuándo. Un PowerUser o Admin también puede cambiar cualquier ajuste para un solo cálculo, en la pantalla Calcular; el resultado lo marca y los ajustes guardados quedan como estaban.

## Cuentas

La app corre en uno de dos modos. Solo, el de por defecto, no pide inicio de sesión: la única persona que la usa es Admin. El modo equipo pide inicio de sesión y tiene cuatro roles: Reader ve resultados, Creator además escribe entradas y calcula, PowerUser además cambia ajustes, tarifas y costos, y Admin además administra cuentas. El primer Admin se crea en la línea de comandos (ver el README); después un Admin agrega personas, cambia su rol, pone una contraseña nueva o desactiva una cuenta en **Cuentas**. El último Admin activo no se puede quitar.
