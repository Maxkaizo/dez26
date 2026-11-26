from pyspark.sql import SparkSession

spark = (
    SparkSession.builder
    .master("local[*]")
    .appName("test")
    .getOrCreate()
)

print("Spark version:", spark.version)
df = spark.createDataFrame([(1, "a"), (2, "b"), (3, "c")], ["id", "letra"])
df.show()

input("Spark UI en http://localhost:4040 — Enter para salir...")
spark.stop()

