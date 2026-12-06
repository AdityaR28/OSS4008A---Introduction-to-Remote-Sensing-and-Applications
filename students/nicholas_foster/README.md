
Program Updates:
![First Version of Application Interface](UIPhoto.jpg)

Original UI can be seen in image above. 

Progress Report 1:

Downloading and displaying datasets i wish to use in the application. Includes crop and drought map.

Progress Report2:

Created a simple UI allowing the user to select which crop type band they would like to see.
A drop down menu to the left of the map holds each possible band, and once selected displays.
Next step will be to add a slide for year selection.

Progress Report 3:

Began work on AI assistant. Still needed to complete UI. 

Since then:

Completed work on AI assistant. Fine-tuned to UI which now opens in separate window using Stream lit. Completed work on filters as well as adding a map displaying drought conditions for various years.


Below is the final version of the UI
![User Interface Final](NewUISetup.jpg)

Brief User Manual:
---
Interactive Map
The interactive map is located on the right side of the UI. The program uses the same background map for every year. The user is able to zoom into any location they please. Selected crops can be overlaid onto the map and certain years allow for a map containing drought conditions. 

---
AI Assistant
On the left side of the UI the AI agent is available for the user to ask any question relating to Canadian Agriculture.

---
Crop/Drought Legend
Directly below the map is a legend containing each crop and its corresponding colour. This provides the user necessary information needed to properly analyze the map. Once the user selects the ‘Drought Map’ option, a legend containing its information is displayed under the crop legend.

---
Crop Selection
The crop selection menu is found directly below the AI agent and interactive map. The user can select the “Crop Classification Setting”, after which they can select which crop they wish to see displayed on the map for the selected year. The user is able to select up to 4 crops to view at a single time.

---
Year Slider
The year selector is found at the top of the “Map Controls” section of the UI. The available year ranges from 2011 to 2025. Once the user drags and releases the slider at the desired year, the map reloads and displays the agriculture map for the corresponding year.

---
References/Datasets Used
1.Agriculture and Agri-Food Canada. (2021). Canadian drought outlook. Agroclimate, Geomatics and Earth Observation Division, Science and Technology Branch  
2.Agriculture and Agri-Food Canada. (n.d.). Canada AAFC Annual Crop Inventory [Data set]. Google Earth Engine Data Catalog. https://developers.google.com/earth-engine/datasets/catalog/AAFC_ACI 


---
Drought Map
If the user has selected any year from 2021-2025 the drought map becomes available. When the user clicks the ‘Enable Drought Map’ button, the program overlays the existing map with a dataset containing information on the selected years' drought events. This gives the user insight to affect growing regions.



