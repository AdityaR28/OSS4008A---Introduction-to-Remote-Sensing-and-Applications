# Canada Homes — Interactive Map of Real Estate Canada

**Canada Homes** is an interactive, map-based application for exploring Canadian property records. It brings property locations, listing information, search tools, filters, and an AI-powered question-and-answer assistant together in one web interface.

The application focuses exclusively on Canadian property records, allowing users to explore locations across provinces and territories, search listings, compare property information, and identify geographic patterns.

## Table of Contents

1. Project Overview
2. Application Features
3. Interactive Map
4. Map Zoom and Navigation
5. Searching and Filtering Properties
6. Property Results and Details
7. AI Property Assistant
8. Satellite Imagery
9. Dataset and Data Preparation
10. Technologies Used
11. How to Run the Project
12. Project Structure
13. Limitations
14. Future Improvements
15. Project Information

---

## 1. Project Overview

Finding and understanding property information across Canada can be challenging when records are stored in spreadsheets or CSV files. Canada Homes transforms property data into an interactive map and searchable dashboard.

The application allows users to visualize property locations, explore different regions, apply filters, and examine matching property records without manually searching through large datasets.

A key part of the project is Canadian geographic validation. Province and territory names are standardized, and geographic checks ensure that property coordinates fall within their corresponding Canadian provincial or territorial boundaries.

### Project Objectives

- Visualize Canadian property records using an interactive map.
- Exclude property records outside Canada.
- Explore properties across Canadian provinces and territories.
- Search and filter properties using different criteria.
- Display property information alongside geographic locations.
- Provide an AI assistant for questions about the loaded dataset.
- Support optional satellite imagery for additional geographic context.


## 2. Application Features

| Feature | Description |
|---|---|
| Interactive Map | Displays geographic locations of Canadian property records. |
| Map Navigation | Supports zooming, panning, and exploring different regions. |
| Property Markers | Displays individual property locations and grouped markers. |
| Search | Searches property information, including city, address, neighbourhood, and postal code. |
| Province and Territory Filter | Filters records by Canadian province or territory. |
| Listing Type | Separates properties for Sale and Rent. |
| Property Type | Filters houses, condos, townhouses, apartments, and other available categories. |
| Maximum Price | Filters properties according to a maximum price in CAD. |
| Property Results | Displays matching property records and available details. |
| AI Assistant | Answers supported questions about the loaded dataset and applies relevant filters. |
| Satellite Imagery | Provides an optional Sentinel-2 satellite imagery layer. |

## 3. Interactive Map

The interactive map is the main component of Canada Homes. It provides a geographic representation of the property records remaining after data cleaning and validation.

The application uses **Leaflet** for interactive mapping and **OpenStreetMap** for its standard map background.

Property locations are displayed using the latitude and longitude coordinates available in the cleaned dataset.

Map functionality includes:

- Zooming in and out of different regions.
- Moving around the map.
- Selecting individual property markers.
- Viewing property locations through the results panel.
- Resetting the map to its default view.

The map connects property information with its geographic location, making it easier to explore how records are distributed across Canada.

<img width="1364" height="635" alt="map-overview" src="https://github.com/user-attachments/assets/4b09e8e5-261a-4c1a-89af-24674b86d9ec" />

## 4. Map Zoom and Navigation

Property markers are grouped into clusters when multiple records are close together. This keeps the map readable, particularly when viewing Canada at a country-wide scale.

As the map zoom level increases, clusters separate into smaller groups or individual property markers.

Individual markers can then be selected to explore their corresponding property records.

When a property is selected from the results panel, the map focuses on its recorded location.

Marker positions depend on the coordinates provided by the dataset. Records with identical coordinates may overlap or appear within the same cluster.

<img width="967" height="638" alt="image" src="https://github.com/user-attachments/assets/8a9faf31-f962-4f42-be28-63ce8a9ac28f" />


## 5. Searching and Filtering Properties

Canada Homes includes search and filtering functionality for exploring specific property records.

### Search Bar

The search feature supports matching text across available property information, including:

- City
- Address or property title
- Neighbourhood
- Postal code
- Province
- Description
- Original source-row text

For example, searching for **Toronto** displays matching property records containing that location.

### Province and Territory Filter

The province selector narrows the results to a selected Canadian province or territory.

Available examples include:

- Ontario
- Quebec
- Alberta
- British Columbia
- Nova Scotia

The available options depend on the validated records in the uploaded dataset.

### Listing Type

Two listing categories are supported:

- **Sale:** Properties classified as available for sale.
- **Rent:** Properties classified as rental listings.

### Property Type

Property categories include:

- House
- Condo
- Townhouse
- Apartment

Additional categories may appear depending on the source data.

### Maximum Price

The maximum-price filter allows properties to be limited according to a selected price in Canadian dollars (CAD).

For example, a maximum price of $700,000 displays matching records at or below that amount.

### Combining Filters

Search and filter options can be combined to explore specific property groups, such as:

- Condos in Ontario.
- Rental properties in British Columbia.
- Houses in Ottawa.
- Properties below a selected price.

The Reset Filters feature clears the current selections and restores the broader dataset view.

<img width="394" height="639" alt="image" src="https://github.com/user-attachments/assets/96fa6e89-92e5-48b9-bf96-bace6e42362d" />

## 6. Property Results and Details

The property results panel displays records matching the current search and filter selections.

Available property information can include:

- Property title or address.
- City and province.
- Listing type.
- Property type.
- Price.
- Number of bedrooms.
- Number of bathrooms.
- Property area.
- Description and source information.

Selecting a property result focuses the map on its recorded geographic location.

The results panel initially displays a limited number of property cards. Additional matching records can be displayed through the Load More feature.

The information available for each property depends on the original CSV file. Missing fields reflect information that was not provided in the source dataset.

<img width="1355" height="639" alt="image" src="https://github.com/user-attachments/assets/efa64042-7032-45f5-a42c-b7851211731a" />


## 7. AI Property Assistant

Canada Homes includes an AI Property Assistant that allows users to explore the loaded property dataset using natural-language questions.

### Supported Questions

Examples include:

- "Show rentals in British Columbia."
- "Find homes in Ottawa."
- "Show condos under $500,000."
- "How many property records are in Ontario?"
- "What is the average price of the matching properties?"
- "Compare sale and rental records."

The assistant supports structured queries and calculations using the property records currently loaded into the application.

When supported search criteria are identified, the assistant can apply the corresponding filters to the property interface, connecting its responses with the map and property results.

### Assistant Technology

The assistant combines structured query handling with dataset-based calculations.

It does not use a model trained from scratch on real estate information. Instead, its core functionality relies on predefined query handling and calculations against the loaded property records.

An optional **Gemini API** connection supports broader conversational responses when a valid API key is configured.

Without the API connection, the built-in structured query and dataset-analysis functionality remains available, although broader conversational capabilities are limited.

All dataset-related answers depend on the information available in the uploaded CSV file.

<img width="1363" height="645" alt="image" src="https://github.com/user-attachments/assets/f983a964-eb06-4dc6-8807-b0c860c398b8" />


## 8. Satellite Imagery

Canada Homes includes an optional satellite imagery layer powered by **Google Earth Engine** and **Sentinel-2** imagery.

The imagery provides an additional geographic reference alongside the standard OpenStreetMap basemap.

The satellite layer depends on successful Earth Engine authentication, project permissions, and imagery availability.

If Earth Engine is unavailable, the main property map, search, and filtering functionality can still operate using OpenStreetMap.

Satellite imagery does not independently verify individual property conditions or characteristics.

<img width="975" height="633" alt="image" src="https://github.com/user-attachments/assets/1e379c5f-6071-4d2e-bce1-825ab2690cdd" />

## 9. Dataset and Data Preparation

The application uses a CSV file containing property information uploaded through Google Colab.

The dataset is processed into a standardized structure before being displayed on the map.

### Supported Data Fields

| Field | Description |
|---|---|
| `id` | Unique property record identifier. |
| `title` | Property title or address. |
| `province` | Canadian province or territory. |
| `city` | Property city. |
| `neighborhood` | Neighbourhood information. |
| `postal_code` | Postal code. |
| `listing_type` | Sale or Rent classification. |
| `property_type` | Property category. |
| `price` | Property price in CAD. |
| `bedrooms` | Number of bedrooms. |
| `bathrooms` | Number of bathrooms. |
| `area_sqft` | Property area in square feet. |
| `latitude` | Geographic latitude. |
| `longitude` | Geographic longitude. |
| `image_url` | Property image URL, when available. |
| `description` | Property description or source text. |
| `search_text` | Combined searchable property information. |

### Data Cleaning and Geographic Validation

The data preparation process includes:

1. Loading the uploaded CSV file.
2. Standardizing Canadian province and territory names.
3. Checking country information when available.
4. Validating property coordinates against Canadian provincial and territorial boundaries.
5. Checking for valid geographic coordinates and positive property prices.
6. Mapping source columns into a standardized application structure.
7. Removing duplicate records.
8. Preparing the cleaned dataset for the interactive map.

Geographic validation uses Canadian provincial and territorial boundary polygons to check whether coordinates fall within the corresponding region.

### Records Excluded During Validation

Records may be excluded when they contain:

- Unrecognized provinces or territories.
- Coordinates outside the corresponding Canadian boundary.
- Missing or invalid latitude and longitude values.
- Missing, invalid, or non-positive prices.
- Duplicate entries.

The final number of mapped records may therefore differ from the original CSV record count.

### Demonstration Data

The notebook also includes fictional demonstration records for testing the interface.

These records are not active property listings and should not be interpreted as verified real estate market information.

## 10. Technologies Used

| Technology | Purpose |
|---|---|
| Python | Main programming language for data processing and backend functionality. |
| Google Colab | Development and execution environment. |
| Pandas | Data loading, cleaning, and transformation. |
| NumPy | Numerical operations and data preparation. |
| Shapely | Geographic boundary validation. |
| Leaflet | Interactive map functionality. |
| OpenStreetMap | Standard map tiles and geographic background. |
| Google Earth Engine | Optional satellite imagery integration. |
| Sentinel-2 | Satellite imagery source. |
| HTML | Application structure. |
| CSS | Interface styling. |
| JavaScript | Browser-side functionality and interactions. |
| Python HTTP Server | Serves the application and assistant endpoint. |
| Gemini API | Optional conversational AI integration. |

## 11. How to Run the Project

### Requirements

- Google account.
- Google Colab access.
- Project notebook.
- Canadian property CSV dataset.
- Optional Google Earth Engine access.
- Optional Gemini API key.

### Running the Application

1. Open the project notebook in Google Colab.
2. Select **Runtime → Run all**, or execute the notebook cells in order.
3. Allow the required Python packages to install.
4. Upload the Canadian property CSV file when prompted.
5. Wait for the data-cleaning and geographic validation process to finish.
6. Review the data summary showing the retained and excluded records.
7. Complete Google Earth Engine authentication if satellite imagery is required.
8. Configure the Gemini API key through Google Colab Secrets if broader AI conversational functionality is required.
9. Run the remaining application and assistant cells.
10. Execute the final launch cell to open Canada Homes in a browser.

### Gemini API Key

The Gemini API key is optional.

For security, the key should be stored in Google Colab Secrets rather than written directly into notebook code or committed to a public GitHub repository.

The application can still perform its built-in structured dataset queries without a Gemini API key.

**Runtime Note:** The application runs through the active Google Colab session. The notebook runtime and its server must remain active while the application is being used.

## 12. Project Structure

```text
rawiya_mahveen/
│
├── Code
    └── 03_canada_real_estate_final.ipynb
├── README.md
│
├── data/
│   └── Canada_Homes_Dataset_CSV
│
└── Results/
    ├── map-overview.png
    ├── map-zoomed.png
    ├── search-and-filters.png
    ├── property-results.png
    ├── ai-assistant.png
    └── satellite-imagery.png
```


## 13. Limitations

- **Dataset freshness:** Property information comes from the uploaded CSV and is not continuously updated.
- **Data accuracy:** Missing, outdated, or inconsistent source information can affect results.
- **Geographic precision:** Property markers depend on the coordinates supplied in the dataset.
- **Listing classification:** Sale and Rent categories depend on the original listing information.
- **Satellite imagery:** The optional imagery layer requires Earth Engine access and authentication.
- **AI functionality:** Broader conversational responses require a configured Gemini API key.
- **Application hosting:** The current application runs through Google Colab rather than a permanent public hosting service.
- **Property verification:** The application does not independently verify property ownership, availability, listing accuracy, condition, or market value.

## 14. Future Improvements

Potential improvements include:

1. **Permanent Deployment:** Hosting Canada Homes on a permanent platform instead of relying on Google Colab.
2. **Canadian Data Sources:** Integrating reliable Canadian property data sources with documented update schedules.
3. **Improved Data Quality:** Strengthening duplicate detection, listing classification, price validation, and geographic accuracy.
4. **Additional Filters:** Adding bedroom, bathroom, property-area, and price-range filters.
5. **Advanced Map Visualization:** Introducing density maps, provincial summaries, and improved cluster visualization.
6. **Historical Property Analysis:** Exploring changes in property records over time when reliable historical data is available.
7. **AI Assistant Improvements:** Expanding supported questions, improving response accuracy, and strengthening dataset-grounded answers.
8. **Interface Improvements:** Enhancing accessibility, responsiveness, navigation, and overall user experience.

These improvements represent potential future development rather than completed functionality.

## 15. Project Information

**Project:** Canada Homes — Interactive Map of Real Estate Canada

**Course:** OSS4008A

**Project Type:** Interactive Geospatial Data Exploration Application

**Development Environment:** Python / Google Colab

Canada Homes demonstrates how property records can be cleaned, geographically validated, and transformed into an interactive mapping application. By combining data processing, geographic visualization, property filtering, and dataset-focused question answering, the project provides a centralized platform for exploring Canadian real estate information.
