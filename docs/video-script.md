# Video script: Power BI dashboard (about 4 minutes)

**0:00 Intro.** "This is a Power BI dashboard on the Olist Brazilian e-commerce dataset from Kaggle:
nine related tables and about 100,000 orders from 2016 to 2018."

**0:20 Data and model.** Open Model view. "Orders is the centre. Items, payments and reviews
connect to it, with customers, products, sellers and a date table around it. This is a star schema,
all one-to-many relationships." Mention Power Query: joined English category names, reduced 1M
geolocation rows to 27 states, built the date table.

**1:00 Page 1, Executive Overview.** "Revenue is 13.6 million. Orders 99 thousand. 2018 is 20 percent
above 2017." Click year slicer 2017, then clear. Point to the top-10 categories and state bars:
"Sao Paulo alone is 38 percent of revenue."

**1:50 Page 2, Customers.** "96 thousand unique customers, but only 3 percent bought twice."
Show payment share: "78 percent pay by credit card, 18 percent boleto." Click a state in the bar chart
and show the other visuals filter.

**2:40 Page 3, Delivery.** "91.9 percent of orders arrive on or before the estimated date, average 12
days." Show orders by delay bucket and the scatter: "states with slower delivery tend to have lower
review scores."

**3:20 Page 4, Sellers and products.** Treemap, top sellers table, price vs volume scatter.

**3:45 DAX.** Open `measures.dax` or the measure pane: show `On-time Delivery %` and `Revenue YoY %`.

**4:00 Close.** "Code, data download script and the project file are on GitHub."

Before recording: refresh the report, check the six numbers in the README, close other windows.
