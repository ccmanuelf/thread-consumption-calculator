# Guía de uso

Esta calculadora estima el hilo de coser de un estilo: por operación, por prenda y por orden, para cada hilo, con los conos a comprar. Busca una estimación muy buena y realista a partir de buenos valores por defecto, no una cifra exacta. Cada número muestra de dónde vino.

La calculadora se basa en métodos publicados (la geometría de la puntada y las tablas de consumo de los fabricantes de hilo) y sus resultados se han comparado con estudios publicados. Cada valor por defecto es un punto de partida: el Usuario avanzado y el Administrador pueden cambiar cualquiera para que se ajuste a su taller.

## La revisión rápida

La aplicación abre en **Revisión rápida**, para todos los roles: una pregunta, "¿Me alcanza el hilo para esta orden?", y una respuesta. Elija la prenda (la muestra, o el resultado guardado más reciente de cada producto), luego escriba las prendas de la orden y, si lo conoce, el grosor de la tela. Un campo en blanco toma el valor del sitio, como en **Calcular**; una costura con su propio grosor lo conserva. La respuesta es el hilo de la orden en peso, todos los hilos juntos, con el desperdicio incluido, y debajo el hilo por prenda. Escriba el hilo en existencia para ver si cubre la orden. **Ver cómo se calcula** muestra lo que usó el cálculo y cada paso con sus números, y abre la misma orden en **Calcular** para las costuras, los conos, guardar y exportar. Las dos pantallas envían la misma solicitud, así que muestran las mismas cifras. El Lector ve una nota en su lugar.

El ejemplo es la muestra sobre tela de 1 mm, para 1,200 prendas, con 1 lb de hilo en existencia.

```example
Prenda: Pantalón de mezclilla, estilo de muestra
Prendas en la orden: 1200
Grosor de la tela: 1 mm
Hilo en existencia: 1 lb
Hilo: spun-polyester-63
Operación: Sobrehilado, 2 hilos; 503; 10 cm × 1; 4 st/cm; 1 mm
Operación: Sobrehilado, 3 hilos; 504; 10 cm × 1; 4 st/cm; 1 mm
Operación: Sobrehilado, 4 hilos; 514; 10 cm × 1; 4 st/cm; 1 mm
Operación: Puntada de seguridad, 5 hilos; 516; 10 cm × 1; 4 st/cm; 1 mm
Esperado hilo por prenda en peso: 0.00094 lb
Esperado hilo para la orden en peso: 1.13 lb
Esperado hilo a conseguir: 0.13 lb
```

## Calcular un estilo

Abra **Calcular**. La primera vez muestra una orden de muestra tomada de un estudio publicado sobre puntadas de sobrehilado y de seguridad en mezclilla, con la guía paso a paso encendida; presione **Empezar mi propia orden** para borrarla, o **Cargar la muestra** para verla otra vez. Escriba primero las operaciones del estilo y luego la orden. Cada operación es una fila: una costura o un evento. Una costura solo necesita su largo, marcado con una estrella; cada otro campo muestra su valor por defecto en gris, y un campo vacío lo toma: la clase de puntada (con su nombre y su código al lado), las veces por prenda, y los hilos de aguja y de looper del catálogo. La densidad (puntadas por pulgada, o por cm), el grosor del material y de dónde sale la razón están en **Ajustar esta costura**, plegados en cada costura hasta que lo abra; su línea dice cuántos tienen un valor, y solo se abre sola cuando un valor pegado necesita revisión. La cantidad de la orden va al final: el hilo por prenda no la necesita. La respuesta empieza con el hilo por prenda en peso, todos los hilos juntos, la cifra para una lista de materiales, con una línea por cada artículo de hilo debajo y el peso de la orden después; se actualiza mientras escribe. Los conos a comprar están al lado, en **Hilo a comprar**. Nada se guarda hasta que presiona **Guardar**. Puede pegar filas de una hoja de cálculo en las filas (nombre, clase, largo, veces, densidad, grosor), y Enter en el último largo agrega una fila.

Bajo la respuesta, el resultado lista las entradas que tomaron un valor por defecto y el cálculo detrás de cada número, y luego, en el mismo orden que cada reporte: cada hilo por prenda y por orden, con el % de desperdicio de ese hilo sumado una sola vez, su peso y sus conos; la razón de cada operación (metros de hilo por metro de costura) y su hilo neto dividido en aguja, looper y cubierta; las advertencias; y lo que cambió este cálculo. Cada número se redondea al más cercano, con la mitad hacia arriba, dondequiera que se muestre, y las líneas bajo la respuesta suman la respuesta como se muestra (el último paso del cálculo enseña cómo). Un resultado guardado antes de que la app escribiera su cálculo lo dice en lugar de mostrar uno.

El cálculo y las dos tablas completas (hilo por artículo, y operaciones) empiezan plegados, para que la respuesta vaya primero: el cálculo se abre con **Ver cómo se calculó** o **Ver el cálculo**, cada tabla con **Mostrar**, y cada uno se cierra con **Ocultar**. Las entradas que tomaron un valor por defecto, cada aviso y lo que cambió este cálculo siempre se muestran. Para el Usuario avanzado y el Administrador, una vez guardado el cálculo, la tabla de operaciones se abre sola cuando una razón medida espera aprobación, con el botón que la aprueba.

El ejemplo resuelto de abajo es una playera genérica con cuatro operaciones, con los ajustes por defecto (15% de desperdicio en cada hilo, conos de 5,000 m, hilo de aguja tex 27, hilo de looper tex 18). Se muestra en metros y gramos, las unidades en las que corre el cálculo. La respuesta pesa el largo por prenda de cada hilo con su tex, los gramos de 1,000 m de hilo: gramos = metros × tex ÷ 1,000, y libras = gramos ÷ 453.59237.

```example
Cantidad de la orden: 1200
Operación: Unión de hombro; 514; 12 cm × 2; 12 SPI; 1 mm
Operación: Costura lateral; 514; 50 cm × 2; 12 SPI; 1 mm
Operación: Dobladillo inferior; 602; 100 cm × 1; 12 SPI; 1 mm
Operación: Pegar etiqueta; 301; 8 cm × 1; 12 SPI; 1 mm
Esperado neto por prenda: 44.1743 m
Esperado por prenda con desperdicio: 50.8005 m
Esperado peso por prenda: 0.997 g
Esperado peso de aguja por prenda: 0.249 g
Esperado peso de looper por prenda: 0.748 g
Esperado hilo de aguja por prenda: 9.2210 m
Esperado hilo de looper por prenda: 41.5795 m
Esperado hilo de aguja por orden: 11065.22 m
Esperado hilo de looper por orden: 49895.38 m
Esperado conos de aguja a comprar: 3
Esperado conos de looper a comprar: 10
```

## De dónde sale cada razón

Cada costura toma su razón de uno de tres métodos. **Calculada de la puntada**, la de por defecto, usa R = A + B × t / s, donde s es el largo de puntada según la densidad y t el grosor, con A y B por clase de puntada de la tabla del fabricante AMANN. **Tabla del fabricante de hilo** usa la razón de Coats para la clase, publicada a 7 puntadas por cm; a cualquier otra densidad el resultado se marca como base distinta. **Medida** usa una razón que usted midió, descrita en la sección siguiente. Una clase sin valor en la tabla elegida detiene el cálculo y nombra la clase y la tabla: nunca se toma prestado el valor de una clase vecina.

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

Cuando midió una costura, elija el método medido. Escriba la razón misma, o los largos de hilo que desenhebró de una muestra de la costura, o los gramos que perdió cada cono mientras se cosía un largo conocido. Un valor medido pertenece solo a ese cálculo, y el resultado lo marca hasta que el Usuario avanzado o el Administrador lo aprueba en la biblioteca; después cualquiera puede elegirlo por su nombre. Una razón obtenida pesando conos ya incluye el desperdicio, así que no se le suma ningún %, y su nota dice "pesando". Las razones desenhebradas o escritas sí llevan el % de desperdicio del hilo.

En el ejemplo, de una muestra de 15 cm de una costura 401 salieron 19.5 cm de hilo de aguja y 62 cm de hilo de looper.

```example
Operación: Costura; 401; 100 cm × 1; 12 SPI; 1 mm; desenhebrado 15 cm: aguja 19.5 cm, looper 62 cm
Esperado neto por prenda: 5.43333 m
Esperado hilo de aguja por prenda: 1.495 m
Esperado por prenda con desperdicio: 6.24833 m
```

## Botones, presillas y otros eventos

Las operaciones por conteo, como botones, ojales y presillas, se cuentan en el producto, como en el muestrario. Agregue una fila de tipo **Evento**, elija el evento de la biblioteca de eventos y escriba cuántos hay en una prenda. Cada evento lleva un largo de hilo y su reparto entre hilo de aguja y de bobina. Todo valor inicial es una estimación y se marca como tal hasta que alguien lo verifica con una prueba de desenhebrado o una cifra del fabricante y el Usuario avanzado o el Administrador actualiza la biblioteca. Seis presillas de pasador a 0.48 m cada una, mitad y mitad:

```example
Evento: belt_loop_bartack × 6
Esperado neto por prenda: 2.88 m
Esperado hilo de aguja por prenda: 1.656 m
Esperado por prenda con desperdicio: 3.312 m
```

## Marcas, fuentes y el rastro

Junto a cada valor el resultado muestra su fuente: default, entered, el nombre de una tabla, measured, mapped, derived o estimated. Aparece una marca cuando una densidad o un grosor quedan fuera del rango para el que se calibró la fórmula (4 a 6 puntadas por cm, y 1 mm, o 0.0394 in), cuando un valor de tabla se usa a otra densidad, cuando un valor es mapeado, derivado o estimado, y para un valor medido aún sin aprobar. Las marcas se listan por fila bajo el resultado y en cada exportación. Abra el rastro de una operación para seguir sus números paso a paso, del largo de puntada al hilo neto.

## El cálculo detrás de cada número

Cada resultado se escribe como fórmulas con nombre, en el orden en que el cálculo las resuelve: el largo de puntada, la razón y el hilo de cada fila, luego cada hilo por prenda y por orden, su peso y sus conos, luego todos los hilos juntos, y el costo para el Usuario avanzado y el Administrador. Cada grupo va entre paréntesis, así que nunca hay que recordar qué operación va primero, y bajo cada fórmula la misma fórmula lleva los números de este cálculo, para revisarla con una calculadora. Cada línea parte de los números tal como se muestran, así que la cadena se puede rehacer a mano. Presione **Ver el cálculo** en la respuesta para ir ahí. La exportación XLSX lleva las mismas fórmulas como fórmulas vivas de la hoja.

## Unidades

Los resultados se muestran en yardas y libras por defecto, y en metros y gramos con el interruptor métrico de la barra superior. El grosor se escribe en pulgadas por defecto, con cuatro decimales (1 mm es 0.0394 in), y en mm con el interruptor. Por dentro el cálculo corre en metros y milímetros y nunca redondea en el camino: solo se redondea lo que ve. Una marca compara un valor con su límite en la unidad en que lo escribió, así que el 0.0394 in por defecto no se marca y 0.04 in sí.

## Resultados guardados y exportaciones

Cada cálculo se guarda tal cual, con sus entradas, sus resultados, la versión de ajustes que usó, los cambios solo para ese cálculo, quién lo hizo y cuándo, y la lista de ajustes distintos de los valores por defecto. Un resultado guardado nunca se edita: calcular de nuevo crea uno nuevo. Abra **Resultados guardados** para leer uno otra vez y exportarlo: el reporte PDF, el libro XLSX y CSV para personas, y el archivo JSON de entrega para otras apps. El PDF abre con una portada que nombra el producto al que pertenecen los números (el **Producto o estilo** y la **Descripción** que escribió, ambos opcionales; si se dejan vacíos, la portada dice que la orden no nombra producto, y lo mismo dicen la respuesta, el CSV y el resumen del XLSX) y responde cada pregunta en una línea (hilo por prenda en peso, conos a comprar, y el costo para el Usuario avanzado y el Administrador), cada una con liga a una sección que se sostiene sola (la pregunta, las condiciones con los valores por defecto marcados, la respuesta y una gráfica), y con la lista de materiales: el color, el calibre y el hilo por prenda en peso y en largo de cada artículo de hilo. El cálculo detrás de cada número sigue a las secciones, y luego las tablas completas en el orden de la pantalla: hilo por artículo, las operaciones, las advertencias y lo que cambió este cálculo; el CSV sigue el mismo orden. El XLSX tiene las mismas secciones y la lista de materiales, con el cálculo como fórmulas vivas en la hoja de cada sección. Las exportaciones son copias del resultado guardado. Las de los usuarios de todos los días no llevan tarifas ni costos, y el archivo de entrega nunca lleva uno, lo exporte quien lo exporte.

## Ajustes y quién puede cambiarlos

**Ajustes** guarda los valores por defecto, el rango de calibración, las tablas de coeficientes, repartos y razones, los factores de puntadas de seguridad, el mapeo de máquinas especiales, la biblioteca de eventos, la biblioteca de mediciones y el catálogo de hilos (tex, color, largo de cono, % de desperdicio y precio de cono por hilo). El Lector y el Creador ven todos los ajustes salvo los precios, solo para leer. Solo el Usuario avanzado y el Administrador cambian un ajuste, y cada cambio guardado crea una nueva versión de ajustes con quién y cuándo. El Usuario avanzado y el Administrador también pueden cambiar cualquier ajuste para un solo cálculo, en la pantalla Calcular; el resultado lo marca y los ajustes guardados quedan como estaban.

## Cuentas

La app corre en uno de dos modos. Solo, el de por defecto, no pide inicio de sesión: la única persona que la usa es Administrador. El modo equipo pide inicio de sesión y tiene cuatro roles: el Lector ve resultados, el Creador además escribe entradas y calcula, el Usuario avanzado además cambia ajustes, tarifas y costos, y el Administrador además administra cuentas. El primer Administrador se crea en la línea de comandos (ver el README); después un Administrador agrega personas, cambia su rol, pone una contraseña nueva o desactiva una cuenta en **Cuentas**. El último Administrador activo no se puede quitar.

## Para el Usuario avanzado y el Administrador

Esta parte de la guía solo se muestra al Usuario avanzado y al Administrador. Los usuarios de todos los días escriben las entradas mínimas, un largo de costura por fila, y calculan con los valores por defecto que usted pone; usted decide cuáles son. En **Ajustes** puede cambiar cada valor que usa la calculadora: la clase de puntada, la densidad, el grosor y el método de razón por defecto, el rango de calibración, las tablas de coeficientes, repartos y razones, los factores de puntadas de seguridad, las máquinas especiales, la biblioteca de eventos, las mediciones aprobadas y el catálogo de hilos con su % de desperdicio, largo de cono y precio de cono. Un valor que cambia deja de ser un valor por defecto, y cada resultado que lo usa lo lista entre los ajustes distintos de los valores por defecto.

Cada cambio guardado crea una nueva versión de ajustes con su nombre, la hora y una nota corta de qué cambió. Las notas se guardan con cada versión y cualquiera puede leerlas en **Versiones de ajustes**; no se muestran en las pantallas principales. Para probar un valor sin cambiar los ajustes, agréguelo en **Cambios solo para este cálculo** en la pantalla Calcular, eligiendo el ajuste por su nombre, y para un artículo de hilo o un evento luego cuál de sus valores (un valor que la lista no tiene, como una entrada de tabla, por su ruta en **Otro ajuste, por su ruta**): el resultado lo marca y los ajustes guardados quedan como estaban. Una razón medida en un cálculo se puede aprobar en la biblioteca desde el resultado de ese cálculo, y desde entonces cualquiera puede elegirla por su nombre.

Los precios de cono y el costo del hilo solo se muestran al Usuario avanzado y al Administrador, en pantalla y en las exportaciones; el archivo JSON de entrega nunca los lleva, lo exporte quien lo exporte. Los precios de la semilla son marcadores redondos: cámbielos por los suyos.
