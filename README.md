# Sales & Cost Price Tool (SPT & CPT)

## 1. Introduction

The **Sales & Cost Price Tool (SPT & CPT)** is a unified application designed to process, calculate, and manage both sales prices and cost prices across multiple business units.  
By combining the previous standalone SPT and CPT into a single, modularized, and faster app, the tool significantly reduces manual work during pricing season.  
It provides a clean interface, optimized backend logic, and direct integration with Skywise datasets, ensuring accurate outputs and seamless workflows for the pricing team.

This tool was made available through the company's proprietary big data tool. Therefore, this repository is only documenting it, and it is not expected to work locally.

---

## 2. Inputs & Outputs

The app interacts with several **Skywise datasets**, both for input (reading catalogs, SKU info, and historical data) and for output (saving processed sales and cost price repositories).

### 📥 Inputs

- **cpt_prod**  
  Contains cost price tool (CPT) input data. Used as the main source for cost price processing, including price breaks, supplier conditions, and validity dates.

- **spt_separate_infos_production_db**  
  Holds production data for Distribution Business (DB) sales price processing, including distribution-specific templates and pricing logic.

- **spt_separate_infos_production_vps**  
  Holds production data for Vendor Provided Services (VPS) sales price processing, ensuring alignment with vendor-specific pricing models.

- **spt_sku_info_production**  
  Contains SKU-level information (material master data, metadata, hierarchy links). Used for enriching pricing outputs with product details.

### 📤 Outputs

- **spt_repository**  
  The main output repository for processed sales price catalogs. All outputs from SPT processing are appended here, providing a centralized and structured location for pricing data.

- **cpt_repository**  
  Stores all historical pricing catalogs. Provides historical context for trends, comparisons, and audit trails during sales or cost price processing.

---

## 3. Repository File Structure

The repository is modularized into clear components:

- **cost_and_sales_price_tool_app.py**  
  Main entry point of the Dash application. Registers the layout and callbacks.

- **data_sources.py**  
  Central module defining Skywise dataset constants and helper functions for reading/writing. Acts as the single source of truth for dataset access.

- **layout.py**  
  Contains the html layout of the tool.

- **assts/styles.css**  
  CSS styles that create the seamless user interface of the tool.

- **cpt_helpers/**  
  Contains modules used by the callbacks to process, parse and format the data as it is transformed by the tool.

- **cpt_callbacks/**  
  Dash callback handlers for UI interactions with the Cost Price Tool. Responsible for listening to the user interface and calling the correct helper functions.  
  Examples:  
  - `upload_and_process.py` → Handles parsing and processing of the data.  
  - `visibility.py` → Makes UI elements visible or invisible depending on processing stage for better user experience.

- **spt_nodes/**  
  Contains modules for directly processing sales price tool data and report production. Includes different flows such as fixed GM and fixed sales price (distribution business logic).

- **spt_helpers/**  
  Contains modules used by the callbacks to process, parse and format the data as it is transformed by the tool.

- **spt_callbacks/**  
  Dash callback handlers for UI interactions with the Sales Price Tool. Responsible for listening to the user interface and calling the correct helper functions.  
  Examples:  
  - `spt_process_data_from_cpt.py` → Handles importing CPT output directly into SPT.  
  - `spt_save_to_skywise.py` → Saves processed SPT data to Skywise repository.

- **utils/**  
  Utility functions used across the project, separated by SPT and CPT.

- **constants/**  
  Contains large variables used in specific parts of the code, to reduce used space in other modules. 

---

## 4. What’s New

This version introduces significant improvements over the previous standalone SPT and CPT:

### 🔧 A — Backend Improvements
- Cleaner, modularized code base 🧑‍💻 → Easier maintenance and future upgrades.  
- Better documentation 📜 → Clear comments and explanations across modules.

### 🎨 B — User Experience Improvements
- New user-friendly interface 🤩  
- Much faster performance 💨  
- Pre-formatted outputs 🐙 → Eliminates manual Excel formatting.  
- Horizontal price breaks 🔥 → CPT now accepts catalogs with horizontal break formats.  
- Direct **SPT ↔ CPT** integration 🔗 → CPT output can be processed directly by SPT.  
- Fixed GM & Fixed Sales Price functionality 🔢 → Tailored for Distribution Business.  
- Centralized repositories 📊 → Easier to locate and manage processed outputs.  
- Humanized templates 👽 → Replaces cryptic CPT template headers with clearer names (e.g., `sup_LT_BDs` → `Lead_Time`).

### ⚠️ C — Things to Note
- New location for CPT and SPT repositories. [link]  
- Fixed GM and Fixed Sales Price input template:  
  `M:\\Share_PM\\ASPX\\Pricing\\Templates\\Sales Price Tool - IPP and DB\\Distribution Business Specific Templates`  

- New CPT input template:  
  `M:\\Share_PM\\ASPX\\Pricing\\Templates\\Cost Price Tool - IPP`  

---

## 5. Credits

This tool was built and maintained by:

- **Daniel Ferrara Bilesky** — Developer, integration and modularization of CPT and SPT.  
- **Alef Shenol Pir & William Shi** — Original CPT logic contributors, whose work served as the foundation for the new implementation.

---

## 6. Additional Notes

- The app is fully compatible with **Skywise Foundry** datasets and leverages in-memory caching for performance boosts.  
- Input and output templates (for DB, VPS, CPT) are available on the shared **M: drive** under:  
  `M:\Share_PM\ASPX\Pricing\Templates`

---

📩 For bug reports, feedback, or feature requests, please contact:  
**Daniel Ferrara Bilesky**
