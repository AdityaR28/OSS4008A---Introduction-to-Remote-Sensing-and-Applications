# Canada Real Estate Map

This project explores the use of remote sensing and AI for building detection and real estate mapping across Canada.

**Work completed so far:**

Since the first meeting, I have started building my Canada Real Estate Map project using Python in Google Colab. I created a basic interactive map using Folium and added location markers representing properties in different Canadian cities.

I also created sample property data to test how the locations would appear on the map. This helped me get started with the map layout and understand how to display location information across Canada.

**Current user interface (UI):**

At the moment, the project has a basic interactive map prototype in Google Colab. It displays location markers on a map of Canada. It is not yet a complete website or dashboard.

**Interactive features:**

- **Map navigation:** Users can zoom in, zoom out, and move around the map.
- **Location markers:** Users can click on markers to view the sample property information associated with each location.

**Current limitations:**

The property information currently uses sample data created for testing purposes. The project is not connected to a real estate listing database yet. I have also not started the satellite imagery annotation or AI building-detection stages.

**What I plan to work on next:**

- Find suitable satellite or aerial imagery for selected locations in Canada.
- Prepare image samples and annotate buildings using LabelMe.
- Start developing an AI model to detect buildings in the images.
- Test the building-detection results and improve the model.
- Add the building information to the interactive map.
- Gradually expand the project to cover all 10 provinces and 3 territories.
- Improve the map and develop a more complete user interface.

**Project files:**

The Google Colab notebook will be saved in the `code/` folder. Screenshots of the current map prototype will be saved in the `results/` folder. This document contains the current project progress and planned next steps.

## Project Development: After Phase I

Following the completion of Phase I, the project moved beyond its initial mapping prototype toward developing a more comprehensive Canadian real estate mapping and analysis platform.

The main focus after Phase I was to improve the property dataset, strengthen the map's functionality, introduce AI-powered search capabilities, and prepare the system for future integration with a web-based user interface.

### Work Completed After Phase I

**1. Expanded the Canadian Property Dataset**
- Expanded the original property dataset from approximately 30,351 records to approximately 40,351 records.
- Organized property information, including location, province, listing type, property type, and price.
- Continued improving data cleaning and validation to make property searches more reliable.
- Worked toward ensuring that the platform displays Canadian properties only.

**2. Improved the Interactive Property Map**
- Continued developing the interactive Canada-wide property map.
- Improved province-based filtering and location searches.
- Worked on making the map respond to selected provinces and search results.
- Improved property markers and map navigation.
- Began addressing geographic validation to prevent properties outside Canadian boundaries from appearing.

**3. Developed the AI-Powered Property Assistant**
- Introduced an AI assistant to allow users to search for properties using natural language.
- Worked on interpreting requests involving provinces, cities, listing types, and property prices.
- Began improving the assistant's ability to understand user questions and retrieve relevant records from the dataset.
- Identified areas requiring further improvement, including search accuracy, filtering, and rental-price analysis.

**4. Improved the Overall User Experience**
- Worked on making the interface more interactive and easier to navigate.
- Identified issues with the property search, map navigation, and Properties tab.
- Continued improving the connection between user searches, property results, and map visualizations.


### Phase II — AI and Geospatial Integration

The next stage focuses on connecting the existing mapping system with artificial intelligence and Google Earth Engine (GEE).

Planned development includes:

- Integrating the notebook with an AI model and Google Earth Engine.
- Displaying an interactive map of Canada as the starting point.
- Allowing users to select a target area directly on the map.
- Providing an option to draw a rectangular selection or enter a specific geographic location.
- Using AI-assisted analysis to identify potential target areas within the selected region.
- Exploring building and geographic features using available geospatial datasets.
- Allowing users to adjust the selected area and map resolution.

Computational requirements will also be considered. Larger geographic areas and higher-resolution imagery may require more processing time and computing resources.

If Phase II is successful, the map and its geospatial analysis capabilities will become part of the main user interface.

### Phase III — Web Application Integration

Phase III will focus on connecting the developed backend to a web-based user interface.

Planned development includes:

- Connecting the Python backend and data-processing functions to the frontend.
- Integrating the interactive map into the main web application.
- Creating dedicated buttons for different project functionalities.
- Allowing users to select a project or analysis option from the interface.
- Reloading the map according to the selected project and its requirements.
- Improving communication between the frontend, backend, AI assistant, and geospatial services.
- Developing a more consistent and responsive user experience.

### Overall Project Vision

The overall goal is to develop an interactive, AI-assisted Canadian mapping platform that combines property information, geographic data, and geospatial analysis in one application.

The project is being developed in stages, with each phase building on the previous work. Phase I established the initial mapping foundation, the work following Phase I expanded the dataset and improved the platform, and Phases II and III aim to introduce more advanced AI, geospatial analysis, and web application capabilities.
