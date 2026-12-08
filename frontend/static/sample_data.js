// sample_data.js - fake pantry items and fake assistant answers for the phone page.
// The page use these only when a switch at top of app.js (USE_SAMPLE_PANTRY or
// USE_SAMPLE_ASSISTANT) is set to true. Now both are false, so real APIs are used.
//
// What we do in this file:
//   Step 1: a few sample pantry items, in same shape the pantry API use
//   Step 2: short sample answers about label words

// Step 1: a few sample pantry items, in same shape the pantry API use.
const SAMPLE_PANTRY = [
  { id: 1, productName: "Rolled oats", labelType: "best_before", date: "2027-01-05" },
  { id: 2, productName: "Greek yogurt", labelType: "expiration", date: "2026-12-03" },
  { id: 3, productName: "Canned tomatoes", labelType: "best_before", date: "2028-06-30" },
  { id: 4, productName: "Honey", labelType: null, date: null },
  { id: 5, productName: "Whole milk", labelType: "sell_by", date: "2026-11-30" },
];

// Step 2: short sample answers about label words. They tell what the words mean and
// never promise that food is safe to eat.
const SAMPLE_ANSWERS = {
  best_before: "\"Best before\" is about quality. The maker says the food is at its best until that date. It isn't a safety date, so look at the food and follow the storage instructions on the package.",
  expiration: "\"Use by\" or \"expires\" is the last day the maker says to use the product. Follow the storage instructions on the package, and don't use it after that date.",
  sell_by: "\"Sell by\" tells the store how long to keep the product on the shelf. It's meant for the store, not a date for you to finish it by.",
  manufacturing: "A \"made on\" or MFG date shows when the product was made. It doesn't say when it runs out, unless the package also gives a shelf life.",
  fallback: "I can explain label dates and tell you the dates on items in your pantry. Try asking \"What does best before mean?\"",
};
