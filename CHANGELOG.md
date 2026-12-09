## 2.2.2 (2026-12-09)

### Fix

- require pysepal 3.8.5 for the asset list error fix

## 2.2.1 (2026-12-08)

### Fix

- give the benefit tags light colours in the light theme

## 2.2.0 (2026-12-08)

### Feat

- rank free sites by their benefits inside the top class
- tag the benefit group of each indicator
- name the compared scenarios without cost layers
- mark the tree-cover constraint as required
- make cost layers optional
- stop on layers without data instead of blocking areas outside LMIC
- show the benefit weight note in the toolbar
- show No data in benefit and cost previews
- show land without data on the suitability map
- report land without data in the dashboard

### Fix

- dim the row highlight of the layer tables in the dark theme
- show the coverage warning in the dashboard, CSV export and comparison
- confirm a coverage stop on the 100 m grid
- dim the benefit tags and turn the toolbar notes into footnotes
- preview layers without data in the area without errors
- give sites where restoration pays the top of the scale
- warn on layers without data on most sites
- give sites with a total cost of 0 the top of the scale
- preview the total cost the index divides by
- show zero values in the benefit layer preview
- compute no-data shares at 1 km and keep stats on their failure
- show a recipe's error in scenario statistics
- cover empty benefit list in the weight message, fit table columns
- harden stretch fallback and benefit class mask
- export benefit classes with 0 as the lowest class
- read only layer themes in dashboard layer charts
- stretch over the whole AOI when it has no restoration site
- stop the index when all benefit weights are 0
- keep land outside a partial constraint layer
- score a benefit of 0 as the lowest class
- stretch the suitability index on 1 km over restoration sites
- explain per-benefit weights in the questionnaire

## 2.1.10 (2026-11-11)

### Fix

- require pysepal 3.8.4

## 2.1.9 (2026-11-10)

### Fix

- create remote result folders with parents

## 2.1.8 (2026-09-03)

### Fix

- pin anyio below 4.15

## 2.1.7 (2026-09-02)

### Fix

- require pysepal 3.8.3
- cap pysepal below 4 and require 3.8.2

## 2.1.6 (2026-07-03)

### Perf

- **memory**: run under jemalloc to bound RSS
- **docker**: poll healthcheck every 20s instead of 1s

## 2.1.5 (2026-06-22)

### Fix

- **aoi**: guard async task completions against cancel/supersede races
- prevent OOM from dense custom AOIs and rework sub-AOI handling

### Perf

- **map**: make hover-label throttle a tunable constant (0.2s)

## 2.1.4 (2026-06-22)

### Fix

- accept benefit weight of 0 when loading recipes

## 2.1.3 (2026-06-18)

### Fix

- keep the AOI validate button loading until the async build finishes
- zoom to the AOI snapshot, not the live trait nulled during import

## 2.1.2 (2026-06-18)

### Fix

- keep discrete limits exact; sub-AOI containment without union
- export + faster constraint limits for large AOIs
- handle large AOIs over EE's 2M-edge geometry limit
- **aoi**: grade LMIC coverage into a tiered soft-gate
- snapshot Recipe.to_dict() so the header inspector isn't stale

### Refactor

- extract _aoi_bbox to its own module, drop lazy imports

## 2.1.1 (2026-06-15)

## 2.1.0 (2026-06-15)

### Feat

- embed map visualization on GEE asset exports (#264)

### Fix

- scenario-compare deadlock and recipe path drift (#266)

## 2.0.0 (2026-05-19)

### Feat

- **map**: Geoman draw, consolidated custom geometries modal, legend overlay
- **aoi**: LMIC gating and async DRAW auto-submit
- **recipe**: add right-panel recipe header with auto-naming
- fallback to a batched process when 429 raised in summary statistics
- improve recipe validation
- validate recipe before loading
- improve fileinput with breadcrums
- update to sepal new fileSystem api
- add --no-cache flag to conda create command in Dockerfile
- get make constraint layers limits asynchronous
- make sure map is clean when we compute the map
- add --no-cache flag to conda create command in Dockerfile
- get make constraint layers limits asynchronous
- make sure map is clean when we compute the map
- use sepal_ui solara map template
- task long running tasks to its own event loop by using the GEEInterface.
- **docker**: add local development environment support
- make sure app loads with dark theme
- configure logger
- use ThemeToggle obj from sepal_ui instead of Solara
- **UI**: open aoi selector as dialog
- do not get_limits on base layer
- adjust aoi style
- import gee session
- instal nvim
- update
- adapt to solara app
- add recipeviewer to all the recipe inputs
- merge main
- scenarios improvement
- merge
- set suitability table dinamically

### Fix

- **map**: address Copilot review comments
- **plots**: unclip echarts tooltips with appendToBody and confine
- **dashboard**: write a real CSV when exporting summary statistics
- clear stale w_id when user types a custom name in layer dialogs
- variable shadowing in batched statistics fallback (#258)
- do not change "object_set"
- update _from_admin_async for GAUL 2024 and add code migration
- update _from_admin_async for GAUL 2024 and clean up tests (#255)
- pin starlette<0.44 to fix Solara startup crash
- migrate GAUL 2015 recipe codes to GAUL 2024 (#254)
- match LMIC countries by ISO3 instead of GAUL numeric codes
- fix pkg dependency issues
- change test env variable:
- make sure we reproject custom images to 4326
- use sepal client to save exported stats
- use olver earthengien-api
- fix splitcontrol bug
- pin uvicorn version. see: https://github.com/widgetti/solara/issues/1101
- sepal_ui latest
- clear attributes
- clean
- reset recipe path when theres no file selected
- add modulename to sepalclient
- recipe folder from session
- fix csv result (#251)
- fix csv result (#251)
- change log to path.home

### Refactor

- **aoi**: tidy imports in custom_aoi_dialog
- change recipe icon
- use sepal_ui common - for solara server configuration (centralizes common assets) - for logging - and trigger build
- migrate to sepal_ui.solara session management
- set logger instead of prints
- improve error handling
- use supervisord
- pass ee session to dashboard
- use eeclient
- add useful packages
- avoid mutate vuetify.theme shared variable, instead create a custom theme object
- wrap icons
- delete outadted locales

## 1.6.0 (2024-08-23)

### Feat

- add a logger to replace prints
- add video recording demo

### Fix

- improve table loading

### Refactor

- run the app all at once

## 1.5.1 (2024-05-09)

### Fix

- remove unused fullscreen widget

### Refactor

- rename output layers

## 1.5.0 (2024-05-07)

### Feat

- show known legends + base layers on preview map
- create a sepal/recipe folder when exporting on gee

### Refactor

- general style customization

## 1.4.0 (2024-04-30)

### Feat

- add overall preview map in tables
- reset dashboard when new recipe is created
- observe after the creation
- make save recipe button always visible in the appbar
- change recipe button color + tune maps styles
- add expression to benefit index table
- create import custom area of interests in seplan map
- paint map layer features with layer's style
- set default root folder to aoi model
- move asset verification to on app initialization
- remove layers when view is reseted

### Fix

- combine constraint mask and benefit mask. - There was a bug that created extra zero pixels in the constraint_index layer because:     - benefit_cost_index layer has its own mask     - Constraint mask has a different mask     - When we updated the benefit_cost_index  mask  we were "activating" some already masked values, which created zero values Now we are basically updating the default benefit_cost mask (plus) with the constraint mask.
- remove ghost events. - As we are not destroying the rows per se, they remained linked to the aoi, I've added a method to unobserve all its callbacks after removing them. - add some useful debug messages - set a default value in the constraintwidgets
- **recipe_import**: closes #232
- remove legacy auth
- authenticate directly in the notebook
- fix new authentication process for new users
- closes #222

### Refactor

- remove legacy functions script
- only multiply by a factor when the scale is smaller than 30 px
- disable the automatic recipe creation
- use a better water for the tree_cover_with_potentnial base layer
- change default layer storage location
- **ercipe_tile**: - Use again max-workers = 2: Catch error in the independent threads by connecting their outputs to the main thread. Errors were caused by double initialization of gee authentication:     - see: https://github.com/12rambau/sepal_ui/commit/3f1d5422f5a07cc95d86c1cc21d90b7141cb4753
- **Seplan**: - benefit_cost_index: don't unmask costs layers. - benefits and costs layer lists: don't fill the masked values with 0
- use just one worker when build UI. There's a kernel error when using more than one related to #227
- remove home folder creation
- improve no home folder message
- set project folder to aoi_view
- set project folder to asset select

## 1.3.0 (2023-12-17)

### Feat

- Export results as csv format
- export as csv

### Fix

- **schema**: set object as valid value for recipe schema on aoi parameter

## 1.2.1 (2023-12-13)

### Fix

- **questionnaire_tile**: remove unused translation key

## 1.2.0 (2023-12-11)

### Feat

- use sepal_ui==2.17 to avoid conflicts with ipyleaflet
- remove pinned requirements. use convenient sepal_ui version

### Fix

- display meaningful error message when resolution is too coarse. related with #220
- **aoi_model**: imports gaul_database from pygaul

### Refactor

- **decorator**: drop debug arg

## 1.1.1 (2023-09-25)

### Refactor

- **__version__.py**: remove __version__.py file and use [[project.version]] in pypoject.toml
- move __version__ file to root

## 1.1.0 (2023-09-21)

### Feat

- allow usage of same layer multiple times. - it will be useful when using continuous layers, i.e. multiple ranges can be selected. - instead of rendering the dashboard with the hardcoded info from the layers, I will use the one comming from the model, so it will remain interactive.
- allow download of all assets in the questionnaire
- close map info dialog on map if different drawer is used and be sure user has read that
- add waiting message
- set default zooms for map and reset event + center object when indexes are created
- set reset methods to both map and dashboard
- display a message with the full recipe path after saving
- improve recipe status and name display. - set recipe name on top of the app (appbar) - set recipe status after recipe name - update recipe "new_change" trait every time something has been edited.
- render components concurrently and simplify alert state to avoid conflicts with concurrent calls
- render components concurrently and simplify alert state to avoid conflicts with concurrent calls
- open info dialog first time map_tile is opened
- open info dialog first time map_tile is opened
- resize preview map when it is open
- resize preview map when it is open
- catch errors on show_map method
- catch errors on show_map method
- use custom drawers to comunicate with components from app
- define custom legends with css to improve visual style
- only apply the vh to .custom_map maps
- function to display preview maps with colors
- function to display preview maps with colors
- update row data from model
- update row data from model
- add hint message to constraint widgets
- create preview AOI dialog
- WIP, set custom dialog to display individual layers on a map
- atomize mask_image process for testing purposes
- import frontend
- use pure html+css to create legend and add nodata color
- set maps default height
- use venv
- use venv
- simplifly ui workflow
- return recipe to initial state if view fails
- return recipe to initial state if view fails
- remove asset from model if the view fails on its build, display an error
- remove asset from model if the view fails on its build, display an error
- add reset methods to reinitiate all questionnaire models
- add reset methods to reinitiate all questionnaire models
- seplan_aoi improvements: AOI MODEL - new AoiModel inheriting from sepal_ui to add updated trait in the model after set the object. - replace clear attributes event to avoid remove updated trait - replace "name" as trigger trait from seplanaoi I used updated. - set map map event that will be listened by custom view and set after data is imported. - add reset method and add reset_view trait that will be listened by custom aoi view to reset widgets as well AOI VIEW - wrap parent methods to listen model instead to interact directly with the view
- seplan_aoi improvements: AOI MODEL - new AoiModel inheriting from sepal_ui to add updated trait in the model after set the object. - replace clear attributes event to avoid remove updated trait - replace "name" as trigger trait from seplanaoi I used updated. - set map map event that will be listened by custom view and set after data is imported. - add reset method and add reset_view trait that will be listened by custom aoi view to reset widgets as well AOI VIEW - wrap parent methods to listen model instead to interact directly with the view
- catch errors with shared alert
- catch errors with shared alert
- table dialog: - add and remove default assets to w_asset element - use shared alert between components form table - use read only on default compontents
- table dialog: - add and remove default assets to w_asset element - use shared alert between components form table - use read only on default compontents
- fix trash can
- fix trash can
- connect recipe build process with map drawers + rearrange recipe action cards
- improve error handling and error messages
- wrap recipe alert as dialog. Improve message displaying
- stablish recipe tile and view structure
- enhance recipe validation process
- remove traits from recipe model and store them directly in the AlertState widget. Pass alert state to tiles to capture progress messages
- increment the max pixels threshold to get raster values
- use link instead of directional link to update map features from model
- set validation schema for recipe file
- set loaod recipe view
- define draft validation method to recipe json files
- define recipe tile components and set state on tiles to improve loading speed
- recipe
- first draft of recipe object
- link custom map layers with model
- complete weighted average approach on benefits
- add method to update value or weights from model
- define an aoi model that merges all types of aois in the module
- move map info to a dialog
- customize custom aoi dialog - only show add element when new geometry is created - hide no items when there's items in the table - adjust messages and keys
- refactor custom aoi dialog and show current features on map
- clean
- clean
- compile questionaire translation keys into one single file
- allow recreation of widgets when model is instantiated
- improve custom slider widget
- set limits according to the type of data
- improve efficiency. - add/edit/remove only specific rows that were created.
- multi type widget
- add asset type
- add nox file

### Fix

- allow none on recipe. It will happen when the app just start at the beginning
- fix recipe schema
- update seplan_aoi model when model is resetted. - Once the sepal_ui.aoi_model is resetted, we have to update the "sepal_aoi" model so it can remove the feature collection from it and stop propagating it trough all the components"
- remove tooltip on btn menu due to a bug that makes it constantly displayed
- remove tooltip on btn menu due to a bug that makes it constantly displayed
- fix units
- use v.html instead of ipywidgets
- fix order of min max values
- reimports
- use add_layer instead of add because add method doesn't create the key attribute to the layers
- fix constraints method to generate the constraints mask
- set proper schema for primary aoi json file
- typo on import data from models
- typo
- allow none on aoi_name when it is just instantiated
- fix typos
- update the computed indices on the map
- edit constraint
- add the Satellite imagery to the dashboard map
- change the format of the dashboard table
- add legend on the result map
- display the subthemes in the questionnaire Fix #107
- display constraints on the final map Fix #78
- replace establishment by implementation Fix #64
- improve constraints inclusion
- set constraints values to -1when disabled Fix #73
- constraints bug when min is 0
- point to master files
- change warning message

### Refactor

- disable csv exportation
- deactivate load from shape button FTM. It will be integrated later on the geometry menu
- make the alerts persistent
- seplan_aoi has its own upadted trait, there's no need to use the sepal_ui updated one
- remove legacy file
- remove legacy file
- use the average cost per hectare instead of total costs
- use more efficient mask. Inverse continuos mask
- reuse asset_to_image
- rename to close_dialog() to avoid conflicts with parent close() method
- use single parent base dialog
- remove height on layout. It doesn't work
- move set_limits workflow to a separate module, so it can be easily tested
- use same meethod names over different models
- use same meethod names over different models
- remove unused files
- individualize dashboard translation|
- ui management: - define a custom and unique dialog alert to be shared among all components from questionnnaire. - capture errors using wrapped alert - define default layers that cannot be removed and minimun quantity in constraints
- remove unused files
- separate dashboard button from map_tile and move it to dashboard. Create a dashboard toolbar
- invere mask annotation on constraints
- rename tables to rows
- set index page
- create keys for alert recipe messages
- use default ui.ipynb as entry point to app session in nox
- reduce code in action cards. set alert messages on events. set component tile mount_id
- drop legacy files
- clean useless notebooks
- separate get full path method from save method
- rename dashboard to statistics
- isolate batch export functions
- adapt dashboard definition to summary_statistics format
- handle ee_constraint image decomposition from list directly in reduce_constraints function
- define visualization on feature draw instead of doing so in the GeoJSON definition. It will help to store the color of the AOI in the aoi_model
- clean functions and typings
- define get methods to themes
- simplify functions, reduce boilerplate code
- breakdown seplan functions to avoid duplication in dashboard
- link feature_collection from sepal_ui.aoi
- add custom aoi model to seplan builder
- make questionnaire models members of tile
- set custom constraint masks for each data type
- homogenize dialog action buttons
- individualize map. create map toolbar
- move elements as dialogs instead of expansion panels
- definition of questionnaire table as tab container
- reorganize file tree and drop priority var name in favor of benefit
- define a single parent table for all constriants
- docstring members, fully link select widget
- remove validate button
- clean leftover
- improve and simplify set rows method
- refactor new components
- remove importation
- reuse components
- add new components to the model
- refactor costs widgets
- refactor constraint table
- refactor priority table
- fix some small bugs
- drop ipywidgets HTML in favor of v.Html
- adap to sepal_ui.aoi parquet structure
- closes #202
- remove title
