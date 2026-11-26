# Guía: levantar y validar Spark en local

Guía rápida para arrancar Spark y comprobar que todo funciona. El historial del problema y las correcciones está en [`bitacora_spark_local.md`](bitacora_spark_local.md).

**Configuración esperada:**
- Java 21 en `/usr/lib/jvm/java-21-openjdk-amd64`
- Spark 4.3.0 en `~/spark/current` (symlink)
- pyspark 4.3.0 en el venv de uv
- Scripts de prueba en `~/dez26/05_batch/`: `test_spark.py` y `test_cluster.py`

---

## 0. Chequeo rápido del entorno

```bash
echo "JAVA_HOME=[$JAVA_HOME]"
echo "SPARK_HOME=[$SPARK_HOME]"
echo "PYTHONPATH=[$PYTHONPATH]"
java -version
spark-submit --version
cd ~/dez26/05_batch && uv run python -c "import pyspark; print(pyspark.__version__, pyspark.__file__)"
```

✅ **Esperado:**
- `JAVA_HOME` apunta a Java 21.
- `SPARK_HOME=~/spark/current`.
- `PYTHONPATH` está vacío.
- `spark-submit` y pyspark dicen la **misma versión** (4.3.0).
- `pyspark.__file__` está dentro de `~/dez26/.venv/`.

---

## 1. Modo local (sin cluster)

No hace falta levantar nada: el script arranca la JVM y la detiene al terminar.

```bash
cd ~/dez26/05_batch
uv run python test_spark.py
```

✅ **Esperado:** se imprime `Spark version: 4.3.0` y una tabla de 3 filas, y la Spark UI responde en http://localhost:4040 mientras el script espera el Enter.

Para comprobar qué motor se está usando, abre la UI en **Environment → Classpath Entries**: los JARs deben venir de `~/spark/current/jars/`.

---

## 2. Binario: `spark-submit` y shells

```bash
# Ejemplo de Pi (solo muestra el resultado, sin logs)
spark-submit "$SPARK_HOME/examples/src/main/python/pi.py" 10 2>/dev/null | grep Pi
```
✅ **Esperado:** `Pi is roughly 3.14...`

```bash
spark-shell      # scala> spark.range(100).count()   → 100      salir: :q
pyspark          # >>>    spark.range(100).count()   → 100      salir: exit()
```

---

## 3. Cluster standalone

### 3.1 Levantar

```bash
start-master.sh --webui-port 8081
start-worker.sh spark://max.localdomain:7077
```

Se usa el puerto **8081** porque el 8080 suele estar ocupado por Airflow o Kestra.

✅ **Esperado:** en http://localhost:8081 aparece `URL: spark://max.localdomain:7077` y **Alive Workers: 1**.

Si cambia el hostname, toma la URL real del master de la parte superior de la UI en `:8081`.

### 3.2 Probar

```bash
cd ~/dez26/05_batch
uv run python test_cluster.py
```

✅ **Esperado:**
- La terminal imprime `Master: spark://max.localdomain:7077` y `Count: 1000000`.
- En `:8081`, la app `test-cluster` aparece en **Running Applications**.
- En `:4040`, la pestaña **Executors** muestra el driver y un executor.

### 3.3 Detener (no olvidarlo)

```bash
stop-worker.sh
stop-master.sh
jps              # solo debe aparecer "Jps"
```

---

## 4. Referencia de puertos

| Puerto | Qué es | Cuándo existe |
|---|---|---|
| 4040 | UI de la aplicación (driver) | Mientras un script, shell o `spark-submit` está corriendo. Si ya está ocupado, usa 4041, 4042, etc. |
| 8081 | UI del master standalone | Mientras el master está arriba |
| 7077 | Puerto del master (`spark://...`) | Mientras el master está arriba |

---

## 5. Problemas comunes

| Síntoma | Causa probable | Qué revisar |
|---|---|---|
| `No such file or directory: .../bin/spark-submit` | `SPARK_HOME` apunta a una ruta que no existe | `echo $SPARK_HOME`, `ls $SPARK_HOME/bin/` |
| `JAVA_GATEWAY_EXITED` o `UnsupportedClassVersionError` | Java ausente o con una versión incompatible (Spark 4.x pide 17 o 21) | `java -version`, `echo $JAVA_HOME` |
| Errores extraños de py4j o de clases | Versión de pyspark distinta de la del binario | `spark-submit --version` contra `pyspark.__version__` |
| pyspark se importa desde `~/spark/...` | Quedó un `PYTHONPATH` activo | `echo $PYTHONPATH`, revisa `~/.bashrc` |
| Alive Workers: 0 | El worker no llegó al master (el hostname no resuelve o la URL es incorrecta) | `tail -n 30 $SPARK_HOME/logs/*Worker*.out` |
| El master no arranca o `:8081` no carga | Puerto ocupado u otro error de arranque | `tail -n 30 $SPARK_HOME/logs/*Master*.out` |

---

## 6. Actualizar la versión de Spark

```bash
V=X.Y.Z
cd ~/spark
curl -sI https://dlcdn.apache.org/spark/spark-$V/spark-$V-bin-hadoop3.tgz | head -n 1    # debe dar 200
wget https://dlcdn.apache.org/spark/spark-$V/spark-$V-bin-hadoop3.tgz
wget https://downloads.apache.org/spark/spark-$V/spark-$V-bin-hadoop3.tgz.sha512
sha512sum -c spark-$V-bin-hadoop3.tgz.sha512
tar xzf spark-$V-bin-hadoop3.tgz
ln -sfn ~/spark/spark-$V-bin-hadoop3 ~/spark/current

cd ~/dez26/05_batch
uv add "pyspark==$V"     # mantener las dos versiones iguales
```

No hace falta tocar `~/.bashrc`: sigue apuntando a `~/spark/current`. Después de actualizar, repite el chequeo de la sección 0.
