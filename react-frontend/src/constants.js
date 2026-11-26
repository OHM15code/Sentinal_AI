export const LOCATION_OPTIONS = [
  "PUBLIC STREET / ROAD",
  "RESIDENCE / HOUSE",
  "APARTMENT / SOCIETY",
  "METRO / RAILWAY STATION",
  "COMMERCIAL MARKET / BAZAAR",
  "PARKING AREA / LOT",
  "BANK / ATM PREMISES",
  "BUS TERMINAL / STAND",
  "HOTEL / RESTAURANT",
  "OFFICE / WORKPLACE",
  "SHOPPING MALL / STORE",
  "HOSPITAL PREMISES",
];

export const DAYS_OF_WEEK = [
  "Monday",
  "Tuesday",
  "Wednesday",
  "Thursday",
  "Friday",
  "Saturday",
  "Sunday",
];

export const PRESETS = {
  "Vehicle Theft": {
    month: 7,
    day_of_week: "Friday",
    hour: 22,
    latitude: 28.6139,
    longitude: 77.2090,
    location_description: "PARKING AREA / LOT",
    domestic: false,
    description: "STOLEN MOTORCYCLE FROM PUBLIC PARKING",
  },
  "Cyber Fraud / UPI Scam": {
    month: 3,
    day_of_week: "Tuesday",
    hour: 11,
    latitude: 19.0760,
    longitude: 72.8777,
    location_description: "RESIDENCE / HOUSE",
    domestic: false,
    description: "UNAUTHORIZED ONLINE UPI WITHDRAWAL SCAM",
  },
  "House Burglary": {
    month: 4,
    day_of_week: "Sunday",
    hour: 3,
    latitude: 12.9716,
    longitude: 77.5946,
    location_description: "APARTMENT / SOCIETY",
    domestic: false,
    description: "FORCIBLE RESIDENTIAL ENTRY AND JEWELRY THEFT",
  },
  "Physical Assault": {
    month: 9,
    day_of_week: "Saturday",
    hour: 21,
    latitude: 22.5726,
    longitude: 88.3639,
    location_description: "PUBLIC STREET / ROAD",
    domestic: false,
    description: "BODILY HARM AND AGGRAVATED PHYSICAL ASSAULT",
  },
  "Domestic Harassment": {
    month: 11,
    day_of_week: "Monday",
    hour: 20,
    latitude: 13.0827,
    longitude: 80.2707,
    location_description: "RESIDENCE / HOUSE",
    domestic: true,
    description: "DOMESTIC PHYSICAL HARASSMENT AND CRUELTY",
  },
};

export const DEFAULT_INCIDENT = PRESETS["Vehicle Theft"];
