// Run THIRD (after create_indexes.js and insert_data.js):

const store = db.getSiblingDB("onlineStoreDB");

function show(title, result) {
  print("\n===== " + title + " =====");
  printjson(result);
}

// 1) Find all products in a selected category
const category = store.categories.findOne({ name: "Electronics" });

show("1) Products in category: " + category.name,
  store.products.find({ categoryId: category._id }).toArray()
);

// 2) Find orders placed by a specific customer (newest first)
const customer = store.customers.findOne({ email: "monica.rafaat@example.com" });

show("2) Orders of customer: " + customer.name,
  store.orders.find({ customerId: customer._id }).sort({ orderDate: -1 }).toArray()
);

// 3) Find orders within a date range (February 2026)
show("3) Orders placed in February 2026",
  store.orders.find({
    orderDate: {
      $gte: new Date("2026-02-01T00:00:00Z"),
      $lt: new Date("2026-03-01T00:00:00Z")
    }
  }).sort({ orderDate: 1 }).toArray()
);

// 4) Update the stock quantity of a product
show("4) Product before stock update",
  store.products.findOne({ _id: 1 })
);

show("4) Update result",
  store.products.updateOne({ _id: 1 }, { $set: { stock: 150 } })
);

show("4) Product after stock update",
  store.products.findOne({ _id: 1 })
);

// 5) Cancel an order (only a Pending order can be cancelled)
show("5) Order before cancelling",
  store.orders.findOne({ _id: 12 })
);

show("5) Update result",
  store.orders.updateOne(
    { _id: 12, status: "Pending" },
    { $set: { status: "Cancelled" } }
  )
);

show("5) Order after cancelling",
  store.orders.findOne({ _id: 12 })
);

// 6) Find products within a price range (500 to 1000, inclusive)
show("6) Products priced between 500 and 1000",
  store.products.find({ price: { $gte: 500, $lte: 1000 } }).sort({ price: 1 }).toArray()
);