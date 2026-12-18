# Five-minute interview notes

### 1. What did you build?
**Simple English:** “I estimated New York taxi trip duration and showed a likely range instead of just one number. I used official taxi records and compared my model with a historical route median.”

**Hinglish:** Baseline ek simple benchmark tha. Agar current route ke January mein 15 ya zyada trips mile, to us route ka median ETA use kiya. Warna January ke sab rides ka median.

### 2. Why did you keep three months separate?
**Simple English:** “January trained the model, February calibrated the interval, and March was for a final test. I wanted to see performance on trips that happened after training and calibration.”

**Hinglish:** Drop-off time se duration ka answer banta hai. Agar usi time ko model input de dete, to pehle se answer bata rahe hote. Isi ko data leakage kehte hain.

### 3. What did the numbers mean?
**Simple English:** “The average absolute error fell from 5.84 to 4.10 minutes. The calibrated interval covered 79.42% of 50,000 held-out March trips, with an average width of 12.36 minutes.”

**Hinglish:** 79.42% ka matlab itni rides ka actual duration range ke andar tha. Ye exact ETA ki accuracy nahi thi. Range bahut wide kar doge to coverage badh sakti hai, lekin range rider ke liye kam useful hogi.

### 4. Why keep the SQL analysis?
**Simple English:** “I grouped trips by pickup zone, destination zone, and pickup hour to find slow route-hour combinations. The minimum trip count keeps a few unusual rides from ranking as an apparent pattern.”

### 5. What would you do next?
**Simple English:** “I would test several later months, see which routes are regularly under-covered, and try adding a distance estimate available at pickup. The current model doesn't use live traffic.”
