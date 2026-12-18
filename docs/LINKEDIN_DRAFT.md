# LinkedIn draft (not posted)

When a taxi app says “18 minutes,” how sure should we be?

I built a trip-time model with an ETA range using NYC Taxi & Limousine Commission Yellow Taxi records. I trained on January, calibrated the ranges on February, and kept 50,000 eligible March trips for the final test.

• The historical route-median baseline missed by 5.84 minutes on average. The model brought that down to 4.10 minutes.
• The range covered 79.42% of actual ride times, just under the 80% target. The average range was 12.36 minutes wide.

The second number matters as much as the first. A range can cover almost every trip if you make it too wide to be useful. My dashboard shows coverage and error by pickup time and highlights some of the hardest routes.

The model uses pickup time and taxi zones, not live traffic or the actual drop-off time. Next, I’d test whether coverage holds up across more months.

#DataScience #MachineLearning #Python #SQL

Add the repository link when it is published. Use the supplied project graphic as the photo.
