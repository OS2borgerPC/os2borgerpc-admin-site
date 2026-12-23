Unreleased
----------

- Upgraded the application runtime to Python 3.12 and Django 5.2, including related backend and Google Cloud dependencies.
- Updated the administration API to Django Ninja 1 and Pydantic 2, and adapted the XML-RPC integration for Python 3.12.
- Updated the frontend build to Node.js 24 and upgraded Bootstrap, Bootstrap Table, jQuery and Sass.
- Adapted job-information popovers and clipboard handling for Bootstrap 5.3.
- Updated Gunicorn, WhiteNoise, Requests, PyYAML, Markdown and python-dateutil.
- Added XML-RPC contract tests and expanded API, storage and two-factor authentication tests.
- Use `CORE_SCRIPT_COMMIT_HASH` as the source for core script imports. The legacy `--commitHash` option is deprecated and must match the configured value.

Version 7.2.0, December 15, 2026
----------------------------

- Added configurable SMTP settings and fixed email sending by correcting the Django SMTP backend configuration.
- Removed the version tag argument for fetching core scripts; the specified commit hash is now used directly.
- Pinned the PostgreSQL image to version 17 to prevent incompatible version changes from breaking the project.

Version 7.1.0, September 15, 2026
----------------------------

- Added client key authentication for the XML-RPC API, so PCs authenticate with a per-client key instead of relying solely on their UID.

Version 7.0.5, September 7, 2026
----------------------------

- Fixed further access-control gaps allowing cross-site actions on API keys, script parameters, associated scripts, job restarts, and event rules.
- Fixed an issue where an API key update request could be used to delete an unrelated site.
- Fixed authorization checks on user account management so they also apply to HTTP DELETE requests, not only form submissions.

Version 7.0.4, September 2, 2026
----------------------------

- Fixed several access-control gaps where site-scoped data (API keys, scripts, PC groups, wake plans, user accounts) could be viewed or modified across site/customer boundaries.
- Added protection so governing configuration keys (e.g. `admin_url`) cannot be edited or deleted through the admin portal UI, matching the existing client-API protection from 7.0.3.
- Fixed a stored XSS vulnerability in script descriptions rendered via Markdown.
- Prevented users from granting account roles higher than their own.

Version 7.0.3, August 14, 2026
-----------------------------

- Prevent clients from setting specific protected configuration keys via the client API.

Version 7.0.2, July 10, 2026
----------------------------

- Updated Django and related dependencies to reduce CVE exposure.
- Added missing `git` dependency.

Version 7.0.1, March 6, 2025
----------------------------

- Added proxy configuration support, enabling OS2borgerPC Admin to run behind a proxy server where SSL can be handled externally.

Version 7.0.0, February 4, 2025
------------------------------

- Global scripts are now versioned and fetched from os2borgerpc-core-scripts.
- Added operations documentation (drift) and related configuration changes to simplify running admin-site.
- Updated links to official OS2 PC and Kiosk ISO image downloads.
- Removed previously locked functionality, including wake plan features.
- Admin-site Docker image is now built and published officially by OS2.

Version 6.0.0, June 18, 2024
----------------------------

- Customers can now create their own sites, via an added user type called called "customer admin"
- Site overview: Add various stats, indicating the number of PCs that are BorgerPC's, Kiosk PC's, activated, online - as well as the number of PCs for each Ubuntu version
- Status: Add various stats, indicating the number of BorgerPC's, Kiosk PC's as well as the number of PCs for each Ubuntu version
- General documentation update
- Improve the layout of the Images and Jobs pages to work better at lower resolutions
- Make page notifications work consistently and change to using bootstrap's instead of something homemade
- PC: Remove an invisible link from a PC to its Security Events
- Jobs: Fix bug where arguments for newly restarted Jobs wasn't shown
- Add weekly cleanup of old Security events and Citizen objects
- Prevent server error when attempting to register a PC with an invalid site name

Version 5.28.0, April 18, 2024
------------------------------

- Fix CVE-2024-1135 (gunicorn) by updating it to 22.0.0
- Make choices input parameter type work in the policy list
- Various updates to changelogs (layouting, draft status, remove a few barely used fields)

Version 5.27.0, April 10, 2024
------------------------------

- Fix bug that prevented jobs related to scripts requiring feature permissions from showing correctly
- Update to Django version 4.2.11
- Add new input parameter type: choices, which give a list of choices
- Make makemessages use the no-obsolete flag

Version 5.26.0, April 08, 2024
------------------------------

- Implement the first part of a change intended to restrict scripts to
  being run on the products that they were intended for
- Add integration with Quria to support login on OS2borgerPC via Quria credentials.
  This integration uses the same Easy!Appointments integration as SMS login.
  The Quria integration is implemented via a general citizen login rpc-function
  that can be reused for future and existing login integrations
- Update Easy!Appointments integration to support varying login duration and quarantine duration
  per computer as well as the option to allow idle logins (idle logins refer to citizens being able
  to login on a computer that requires booking without having a booking if the time until the start
  of the next booking is greater than the login duration
- Update SMS login logic to support phone numbers with unlimited access
- Use checkboxes when adding groups/pcs/etc. to picklists thus allowing
  multiple simultaneous selections
- Show feature permissions on site overview in backend
- Fix global script redirect to work correctly for security scripts
- Add support for hidden users that can only be seen by superusers
- Update requirements
- Add readthedocs.yaml

Version 5.25.0, March 04, 2024
------------------------------

- Fix picklists handling displaying html chars (e.g. quotes) correctly
- Fix leap year bug in backend
- Hide country and testsite from site settings
- Delete the old primitive API

Version 5.24.0, February 27, 2024
---------------------------------

- Fix minor bug in sms login integration
- Add country object related to sites
- Add is_testsite attribute to sites
- Sort site_list for superusers based on country and test status
- Make first group creation use the same form as creation of later groups

Version 5.23.0, February 15, 2024
---------------------------------

- Update rpc.py functions to prepare for removing outdated logic later
- Place .mo files in .gitignore and have the Dockerfile compile them
- Update the handling of security events to accept 3 or 4 parameters and
  only generate logger exceptions during development and testing
- Add final translations. Everything but the database should now be translated
- Add information regarding supervisors on the groups page
- Rename "Versions" to "Images"
- Change user deletion logic so that a user with access to multiple sites
  will only be deleted from one site at a time
- Update to markdownx version 4.0.7
- Fix bug preventing scripts that require feature permissions from being associated
- Fix bug causing scripts that require feature permissions to be shown under security scripts
- Fix bug causing script parameter names with " to be displayed incorrectly

Version 5.22.2, December 6, 2023
--------------------------------

- Allow arbitrary URLs for Easy!Appointments

Version 5.22.1, November 30, 2023
---------------------------------

- Minor adjustments to integration with SMSTeknik and Easy!Appointments

Version 5.22.0, November 28, 2023
---------------------------------

- Add integration with SMSTeknik and Easy!Appointments to support login on OS2borgerPC's via sms verification
  with or without booking via Easy!Appointments required
- Improve the error message when reregistering a PC. Message now includes the name of the already registered PC
- Generalize feature permission for scripts
- Add sites to the /admin overview of feature permissions
- Add site name to cicero validation logging

Version 5.21.0, Oktober 23, 2023
--------------------------------

- Add a new Django Ninja API, available at /api/, a page to generate API keys, and related documentation
- Fix bug: Scripts with new checkbox parameters now get a valid default value in the places where its associated: True
- Default to rerunning associated scripts with changed parameters on new sites
- Make it possible to rerun all completed jobs, not only those that failed
- Add FAQ for commonly asked auditor questions
- UX improvements on the two factor for superuser page
- Remove sorting on the jobs list for a single computer (it didn't work anyway)
- Fix bug: Updated configuration values are now reflected immediately in the list,
  instead of having to press "Save changes" first.

Version 5.20.0, September 18, 2023
----------------------------------

- Expand Security Event / Security Rule system to cover other types of events - in this case specifically an event for when the PC's in
  a group are offline for longer than a specified period of time.
- Added functionality to add Supervisors to a Group who receive the notification instead of the users attached to the
  Security Problem. This makes it possible to reuse a SecurityProblem across locations when you want different recipients for
  the alerts per location.
- Updated the Cicero integration to support preventing simultaneous logins by the same library user and store username/password
  for the Cicero API in the database per site

Version 5.19.0, September 5, 2023
---------------------------------

- Fix wake plan not being sent/removed when adding/removing PC to/from group from PCUpdate
- Use translations in Site documentation and update documentation
- Fix server error when trying to access DeleteView for a nonexistent user, group, PC or wake plan
- Add button to copy job log
- Make job log show chosen arguments for new jobs
- Make changelog its own app
- Avoid saving PC MAC and UID as configurations. Show PC MAC attribute under details
- Remove modal when creating user, instead reuse template used for UserUpdate
- Make mandatory parameters required by the browser when editing a policy script
- Prevent saving a script with an unnamed input, which caused a server error
- Minor improvements to /admin

Version 5.18.0, July 6, 2023
----------------------------

- Remove execute permissions from files that don't need it
- Policy Scripts: Add functionality to optionally rerun policy scripts when their parameters are changed.
- SecurityProblems: Use ID instead of UID. Remove UID.
- Fix server error when trying to access a user from another site
- Remove gateway functionality
- Minor improvements to /admin
- Simplify how settings are loaded

Version 5.17.0, June 6, 2023
----------------------------

- Update Django from 3.2.17 -> 4.2.1
- Fix bug in wake plan validation
- Create new users with the same language set as yourself by default

Version 5.16.0, May 30, 2023
----------------------------

- Add two-factor login for the admin-site
- Restore old links to installation guide and wake plan user guide

Version 5.15.0, May 25, 2023
----------------------------

- Improved display of image version in backend
- Link to different pdf files based on chosen language
- Add error message when attempting to check in with an unregistered machine
- English error message when attempting to register an already registered machine
- Translate text set via javascript

Version 5.14.1, May 8, 2023
---------------------------

- Fix bug causing MandatoryParameterMissingError when saving a group with an associated script that uses password input

Version 5.14.0, May 3, 2023
---------------------------

- Escape contents of security event log before outputting it to the page.
- Fix and change favicons.
- Require login to view documentation.
- Allow changing values of associated script inputs to empty strings.
- Remove superusers from the list of people a Security Event can be assigned to.


Version 5.13.0, April 18, 2023
------------------------------

- Add language variability and allow Danish, English or Swedish.
- Add default values for script inputs.
- Fix sorting for last_seen on status page.
- Show paid_for_access_until on sites overview in backend.
- Switch from custom DB image to default postgres image in docker-compose.yml.
- Don't redirect to a hidden script when entering scripts subsection.

Version 5.12.0, March 15, 2023
------------------------------

- Update URLs to installation guides, use more generic names.
- Remain on selected security rule after saving it.
- Allow all characters in script names without issues with Associated Scripts.
- Remove unmaintained gateway documentation.

Version 5.11.0, February 23, 2023
---------------------------------

- Make computers/json API work again.

Version 5.10.3, February 2, 2023
--------------------------------

- Update Django version to latest patch release: 3.2.17.
- Run most recent black version.
- And info on how to build the documentation.
- Update the documentation.
- Show OS2BPC client version in the backend for the PC table.

Version 5.10.2, January 12, 2023
--------------------------------

- Give proper errors and error messages when attempting to name a user an existing name, or visiting a
  group by a nonexisting ID.
- Don't give a server error when using one of the new global script redirects and you aren't logged in.
  Redirect to the login page instead.
- Rewrite some hardcoded danish to english and use translations there instead.
- Replace magic numbers with readable names when checking for privileges.

Version 5.10.1, December 19, 2022
---------------------------------

- Fix bug where security problems showed up on the groups for other sites on the group page.

Version 5.10.0, December 14, 2022
---------------------------------

- Wake plan: Launch new section to handle startup and shutdown times, including related.
  documentation, guide and test data.
- Global script redirect by ID or UID.
- Improved backend validation of user permissions when deleting a script.
- Assorted consistency fixes throughout the site.

Version 5.9.3, November 9, 2022
---------------------------------

- Prevent computers from being re-registered - print an error message if it already exists on the adminsite.
- Site admins: Fix it so site admins can delete their own scripts and security problems again.
- Scripts: Select global scripts by default instead of local.
- Changelog: UI refinements.
- Changelog: Fix bug so refreshing after writing a comment doesn't re-post the comment.
- Jobs: Fix bug where "Status" was hidden at lower resolutions instead of "Batch".
- Jobs: Don't show batches with empty names in the collapse.
- Jobs: Show batch name as part of the link column to save on space for lower resolutions.
- Add a justfile for a better/faster development workflow, containing common commands.
- Images: Fix the links to download older images so they work again.
- Views consistency, use RedirectView instead of redirecting in a function, more consistent template directory
  structure, delete unused template.
- /admin improvements.


Version 5.9.2, September 26, 2022
---------------------------------

- Changelog: Redesign the list/overview page somewhat.
- Jobs list: Handle deleted users so they don't cause server errors.
- Fix script annull button so it doesn't rather arbitrarily reset things it shouldn't.

Version 5.9.1, September 16, 2022
---------------------------------

- Revert global scripts as default as it didn't quite work as intended yet.
  To be continued!

Version 5.9.0, September 16, 2022
---------------------------------

New in this version:

- Add News page where customers can be informed of new additions,
  changes or identified bugs in adminsite, images, client or scripts.
- You can now handle multiple security events at the same time.
- Fix bug where input parameters were set back to mandatory unintentionally.
- Fix bug where a date or an integer input parameters couldn't be set to
  optional as it caused a server error.
- Globals scripts page is now loaded by default instead of local scripts.

Version 5.8.1, August 26, 2022
------------------------------

New in this version:

- Make it possible to delete SecurityProblems / SecurityRules.
- Fix a small bug when adding a new checkbox parameter, so it starts with
  mandatory off, as otherwise the checkbox won't accept not being "checked"
  (it will only have one state).

Version 5.8.0, August 25, 2022
------------------------------

New in this version:

- Make it possible for everyone to set script parameters as mandatory or not.
- Fix a bug so mandatory isn't re-enabled every time "Gem ændringer" is
  pressed.
- Update django dependencies.
- Small updates to the documentation.
- RPC: Accept empty 'started' and 'finished' from clients, so machines with
  such jobs in their backlog check in correctly again.
- Minor improvements to /admin.
- Make JobSearch available only to users belonging to the site or superusers.
- Add "Check all" checkboxes when running scripts on PC's or PCGroups.
- Restrict "Site Users'" privileges: They can't add, edit, or delete other
  users, or delete scripts any more.
  Only "Site Admins" can do those now.
- PCGroups no longer have an UID but use ID instead. This also changes their
  URL's.
- Fix server error when in some cases you both add and delete scripts from
  a policy.

Version 5.7.0, July 12, 2022
----------------------------

New in this version:

- Add input type password, admin site now hides the value of passwords.
- Fix security events search in django admin.
- Show UID for PC in PC page and make UID unique.
- Add a batch per site when using the maintenance script maintenance command.
- Fix to remove redudant filename for policy scripts.

Version 5.6.5, June 28, 2022
----------------------------

New in this version:

- Allow pushing security events with different date formats
  (for example with or without seconds).
- Make associated scripts easily editable in Django Admin.

Version 5.6.4, June 21, 2022
----------------------------

New in this version:

- Add password input field for scripts.
- Refactor rpc.get_instructions for increased readability and performance.
- Fix Cicero pincode input to allow leading zeroes.
- Small fixes to Fixtures, Django admin and Job view.

Version 5.6.3, June 8, 2022
---------------------------

New in this version:

- Add maintenance script support (scripts run as superuser).
- Add a database index on PC uid field.
- Move print_db_files management command to the correct place.
- Remove flake8 from linters.

Version 5.6.2, June 2, 2022
---------------------------

New in this version:

- Make PCGroup uid unique.
- Make PCGroupAdmin nicer.

Version 5.6.1, June 2, 2022
---------------------------

New in this version:

- Add custom error pages (403, 404, 500).

Version 5.6.0, May 30, 2022
---------------------------

New in this version:

- Security events: The log will henceforth be empty: Indicate this.
  better than a blank space.
- Security events: Show both occurred and received times.
- Security events: /admin/ improvements to security events.
- Fix batch names: Leave empty unless it's an associated script.
- Fix security problem links to its added groups.
- Security issue: Deny access to viewing computers of other sites.
- Security issue: Deny access to viewing local scripts of other sites.
- push_security_events: ignore nonsensical events and log them.
- Make securityproblem UID globally unique.
- Remove null from TextFields and CharFields.

Version 5.5.1, May 3, 2022
--------------------------

New in this version:

- Add time inputtype.
- Make date inputtype a date instead of date and time.
- Send script names to clients running them.

Version 5.4.2, April 12, 2022
-----------------------------

New in this version:

- Fix sorting of computer name on Status page.
- Add totals above picklists in Computere and Grupper.

Version 5.4.1, April 1, 2022
----------------------------

New in this version:

- Reordering policy scripts is now possible.
- Add link from Jobs page to PC.
- Add created field for Site and Jobs, display it for PCs and Jobs.
- More info on Sites overview.
- Remove author field.

Version 5.3.1, March 21, 2022
-----------------------------

New in this version:

- Make Versions page render correctly.
- Update Django version.

Version 5.3.0, January 26, 2022
-------------------------------

New in this version:

- Run black on the python codebase.
- Setup black in the pipeline.
- Two factor authentication page created.
- Picklists: selected elements are now links instead of just plaintext.
- Jobs: improved job restart UX with name and computer instead of ID.
- Status: count online/all_pcs instead of online/activated.
- Image versions: Redesign page.
- Add checkbox input type.
- Fix AssociatedScriptParameters being added when new ScriptParameters.
  are added to a script.
- Fix link to Configuration documentation.
- Make AssociatedScriptParameters that are files easily downloadable.


Version 5.2.1, January 3, 2022
------------------------------

Hotfix:

- Added SERVER_EMAIL in settings to enable crash email.


Version 5.2.0, November 25, 2021
--------------------------------

New in this version:

- Added RPC endpoint for citizen/audience login for integration with a
  third-party authentication system like Cicero (e.g.).
- Added Citizen model to represent logged-in citizens.
- Site edit restored in frontend - this allows library users to change
  user login & quarantine durations.
- Site ID no longer displayed in configuration.
- Performance: Packages, package lists and distributions are removed.
- Upgraded to Django 3.2.9 - newer versions of a lot of other packages
  as well.

Version 5.1.1, October 20, 2021
-------------------------------

New in this version:

- Fix bug making it difficult to add policy scripts

Version 5.1.0, October 20, 2021
-------------------------------

New in this version:

- Fix bug not allowing script running on groups
- Fix bug not allowing job restart or copy-pasting the log
- Fix hover on pagination buttons, now indicating they're clickable
- Fix add new policy script, so clicking on the local/global badge adds the script as well.
- Wider, more readable job log window
- Scroll in job log and policy script search windows instead of the entire page
- Add information about online/offline, active/inactive computers on status page
  Related: For pcs that aren't activated, don't show the status instead of showing "Offline".
- /admin/ improments to AssociatedScripts and Configurations

Version 5.0.0, August 8, 2021
-----------------------------

New in this version:

- Overhaul user interface.
- Add pagination on Jobs and SecurityEvents.
- Add Script categories.
- Overhaul Script model (created by, updated by, maintained by magenta, author fields).
- Add Script search.
- Make local scripts deletable.
- Make groups deleteable.
- Add Django admin improvements (jobs run per script, number of computers per site etc.).
- Add generic Magenta login page.
- Remove create, update, delete capabilities for Sites.
- Overhaul documentation.
- Update translations
- Update jQuery to 3.5.1.
- Update Bootstrap to version 5.


Version 4.3.2, June 30, 2021
----------------------------

New in this version:

- Fixed bug allowing users to be deleted even if they've
  run a script or have been assigned a security issue.
- Add reference in README to Read the Docs documentation

Version 4.3.1, June 21, 2021
----------------------------

New in this version:

- Prevent users from seeing local scripts on other sites.
- Enable setting of Google Cloud Storage custom endpoint.
- Avoid crash (HTTP 500) on /sites/ URL when not logged in.


Version 4.3.0, May 11, 2021
---------------------------

New in this version:

- Allow users to be on multiple sites so they don't need to have more
  than one login.
- Fixed bug so that user type can now be changed in GUI.
- Fix failing documentation links.
- Update technical documentation and move it to Read The Docs.
- Improved site information in admin site.


Version 4.2.0, April 9, 2021
----------------------------

New in this version:

- "BibOS" renamed to "OS2borgerPC" everywhere.
- Packages functionality removed from front end.
- Navigation error when deleting PC fixed.
- django-extensions added for shell-plus capabilities.
- Avoid file clashes in Google Cloud Storage.
- Security fix: Django upgraded to version 3.1.8.


Version 4.1.6, January 28, 2021
-------------------------------

New in this version:

- Proper setup of logging - adjustable log level to stdout, ERROR and above
  always emailed to admins.
- A number of crashes (HTTP 500) on missing resources fixed (return 404 instead).


Version 4.1.5, January 27, 2021
-------------------------------

New in this version:

- Files from Google data buckets (MEDIA_ROOT) are served with
  signed-urls.


Version 4.1.4, January 25, 2021
-------------------------------

New in this version:

- Collectstatic is run at build time, not at startup.


Version 4.1.3, January 21, 2021
-------------------------------

New in this version:

- Don't crash (HTTP 500) if script code is not found - allow user to reupload.
- Fix handling of paths to MEDIA_ROOT in Docker image.
- Standardize handling of static media (CSS, Javascript, etc.).


Version 4.1.2, January 19, 2021
-------------------------------

New in this version:

- Application crashes if DB not correctly configured or mandatory
  settings are absent.
- Support for Google Cloud Storage.
- Ensure that ALLOWED_HOSTS is a list.
- Set 2s timeout for database connections.


Version 4.1.1, January 12, 2021
-------------------------------

New in this version:

- Fixed bug in CI script.


Version 4.1.0, January 12, 2021
-------------------------------

New in this version:

- Server now to be deployed with Docker.
- Gitlab CI added, including automatic build and push of new Docker images.
- Development environment with docker-compose.
- Documentation updated accordingly.
- Deprecated installation methods removed.


Version 4.0.0, December 10, 2020
--------------------------------

New in this version:

- Support for image versions in admin system.
- Upgraded to Python 3.8 and Django 3.1.4.
- Client: Replaced the lock file logic to better support failure
  recovery.


Version 3.1.3, October 18, 2019
-------------------------------

Bugfix release. Fixed in this version:

- #27486: Policy scripts are now executed when a borgerpc is added to a group through the computer-view.
- #30173: Scripts parameters are now being saved in the right order, to avoid integrityerror.
- #30520: All documentation pages are accessible again.
- #31066: Forward slashes in group names are now supported.


Version 3.1.2.1, June 27, 2019
------------------------------

Infrastructural release. Fixed in this version:

- #27325: Deploying new versions should no longer result in migration conflicts


Version 3.1.1, March 25, 2019
-----------------------------

Minor bugfix release. Fixed in this version:

- #23873: The assignee list for security warnings is now a list of site users rather than system users
- #27408: The script list used when constructing a group policy is now in alphabetical order
- #27432: Policy script file parameter validation no longer demands that files be re-uploaded


Version 3.1.0, February 25, 2019
--------------------------------

- Support for associating scripts with groups (policies)
- Logging out of the admin system now works more reliably
- Users with staff access no longer have access to other sites' user information
- Bumped the bibos_client version to 0.0.5.0:
  - To support policies, clients now run scripts in a predictable order
  - Clients now send their bibos_client version to the administration system
- Bumped the bibos_utils version to 0.0.3.1:
  - A bug that could occasionally clear client configuration files has been fixed


Version 3.0.1, January 16, 2019
-------------------------------

- json data exposing existing computers on a given site can now be reached from %domain%/%site_id%/computers/json/


Version 3.0.0.3, Juli 02, 2018
------------------------------

Hotfix. New in this version:

 - Empty strings should only be used when checking input-fields


Version 3.0.0.2, Juni 28, 2018
------------------------------

Hotfix. New in this version:

 - Make the input-fields work again in script parameters


Version 3.0.0.1, Juni 13, 2018
------------------------------

Hotfix. New in this version:

 - Fix error in login
 - Correct the var path
 - Make bibos_client upgrade and remove netifaces requirement


Version 3.0.0, Juni 5, 2018
---------------------------

- Python 3 and Django 1.11 compatible code (admin-site)
- “Removal” of the upgrade management
- Jobs are now associated with a user
- UID is generated on the admin side
- settings.py uses an environment-file to differentiate dev/prod
- Post install script added for development

Version 2.3.3.1, February 23, 2017
----------------------------------

Hotfix. New in this version:

- Bumped bibos_client number to 0.3.2


Version 2.3.3, February 23, 2017
--------------------------------

- Ubuntu 16.04 is added as a closed distribution.


Version 2.3.2, October 24, 2016
-------------------------------

- If no network connection, lock for jobmanager is released.
- Documentation has been added, describing that the system is not
  showing security events until after the computer package list
  has been uploaded.
- Lokationsfeldt er blevet tilføjet til computerne, og dato format
  ændret til dansk.


Version 2.3.1, September 22, 2016
---------------------------------

- Backwards compatibility: If security dir is missing, security is ignored.
- Migrations committed, WSGI script is fixed.
- Performance improvements (don't load all jobs and batches)
- Technical documentation was broken after upgrade to Django 1.8.
- Allow one security script to work with several rules.
- The version number for the bibos_client is bumped to 0.0.3.1.


Version 2.3.0, June 30, 2016
----------------------------

- Security warnings are added - a whole new subsystem which can generate
  warnings about suspicious activity on the client computers. It is
  possible to create security scripts, which will run on the clients,
  detect events and create corresponding security warnings. It is
  possible to see a list of active computers & thus to detect if the
  admin system has lost contact to certain computers, which my be used
  to wrong purposes.
- Bug in date format is fixed.
- System is upgraded to Django 1.8.
- The version number for the bibos_client is bumped to 0.0.3.0. It now
  supports the security warning subsystem.


Version 2.2.5.1,  April 6, 2016
-------------------------------

Hotfix. New in this version:

- Add LoginRequired mixin to the PC Update view.


Version 2.2.5.1,  March 21, 2016
--------------------------------

Hotfix. New in this version:

- The version number for the bibos_client is bumped to 0.0.2.6.


Version 2.2.5,  March 21, 2016
------------------------------

New in this version:

- Upon registration to the admin system, the bibos client tries to auto
  detect the operating system so the correct distribution will be chosen.


Version 2.2.4,  June 13, 2014
-----------------------------

Rollback of model changes in hotfix 2.2.3.2, retain failed upgrade management.

- The model changes, i.e. the bookkeeping with added and removed packages,
  caused serious performance problems. These have been rolled back.
- The changes that set "pending upgrade" packages back to "upgrade possible",
  i.e. to avoid automatic generation of new job upon failure, has been
  retained. This solves the problem the libraries were having in practise.

This version should be considered stable. At the time of writing, we're not
aware of any serious issues.


Version 2.2.3.1,  June 3, 2014
------------------------------

Hotfix. New in this version:

- During update of package info, clear lists of submitted packages instead of
  cycling through them. Note, this is an optimistic strategy. The goal is to
  avoid the catastrophic performance problems which were presumably due to the
  recalculation of these lists against all installed packages.


Version 2.2.3,  May 28, 2014
----------------------------

New in this version:

- Prevent package upgrades from looping upon failure. This is done by removing
  submitted package upgrades from the "to upgrade" list, so they're not picked
  up next time the job manager runs.


Version 2.2.2, February 4, 2014
-------------------------------

New in this version:

- Fixed type bug (comparison between integers and strings) which caused the
  performance issue to regress (ticket #9611).


Version 2.2.1, February 3, 2014
-------------------------------
New in this version:

- Package lists are only synchronized between client and server if number of
  updates changes (solves performance issue cf. ticket #9611).
- Design bug when adding to long list of groups fixed, cf. ticket #9097.
- Crash when trying to sort job list under PC fixed (ticket #9548).
- Developer documentation updated and improved.


Version 2.2.0, December 27, 2013
--------------------------------
New in this version:

- Stale locks are avoided by introducing Unix-style file locking instead.
  Previously, a crashed job would leave a dangling log on the client computers,
  which in turn would cause the job manager to terminate immediately, because
  it thought that another instance was running. This meant that the admin
  system would lose all contact with the machine and the lock had to be removed
  manually for the admin system's control with it to resume - yielding bugs
  such as #9320. With the new locking style, a lock set by a process will always
  disappear when the process terminates. This means that crashing jobs can no
  longer cause a client computer to lose contact with the admin server.

This is the first "final release" following the critical bug fixes in the 2.1.*
series, and this version concludes the first phase of the BibOS Admin project.


Version 2.1.2, December 23, 2013
--------------------------------

New in this version:

- Performance problem in jobs list is solved by allowing user to choose between
  different lengths (cf. ticket #9301).
- Status label to be shown translated on PC job lists (ticket #9339).
- Stay on selected PC even if it's in the bottom of a very long list of
  computers (ticket #9342).


Version 2.1.1.3, December 17, 2013 (hotfix)
-------------------------------------------

New in this version:

- bibos-client fixed so that it always sends status info - not only when jobs
  are executed, cf. ticket #9634.
- Server fixed so that packages pending for installation are always installed,
  even if we ask the client to upgrade its package info - also cf. #9634.


Version 2.1.1.1, December 4, 2013
---------------------------------

New in this version:

- The system defined "wanted packages" as packages in the *distribution*
  plus/minus the packages that were explicitly added or removed through the
  admin interface. This means that packages that were installed manually or
  through a script on the individual computer would be removed because they
  were neither in the distribution nor in the add list, and packages in the
  distribution that were removed on the individual computer would be added.

  Since the gateway needs a number of packages that were not added through the
  admin interface, this means it was basically nuked as soon as the
  synchronization started working, as we've seen with ticket #9383.

  From now on, the system will define "wanted packages" as *all packages
  currently present on the machine* plus all packages explicitly added in the
  admin system, minus all packages explicitly removed through the admin system.

  This creates a new problem, namely that packages which were added (or removed)
  through a group will no longer be automatically removed (or added,
  respectively) when a computer is removed from the group. That should probably
  be dealt with by a special field which specifies whether a package was added
  through group membership and should be removed if it's no longer demanded by
  any group. This is a task for a future version of the system.


Version 2.1.1, November 25, 2013
--------------------------------

New in this version:

- File parameters were renamed when running scripts more than once, #9100.
- User interface bug would hide group list if a group had many computers in it,
  #9097.
- Major overhaul of user interface.
- Update synchronization improved (not fixed).


Version 2.1.0, October 11, 2013
-------------------------------

New in this version:

A lot of bugs have been fixed, and the design has been thoroughly
polished.

A brief summary:

- Spaces and other special characters are now allowed (though discouraged,
  in the case of spaces *strongly* discouraged) in URLs.
- JQuery is hosted locally and not loaded from another host.
- "System" site is added to host system scripts.
- Scripts to install LibreOffice 4 and Oracle's Java are added.
- The documentation has been finished.
- Technical documentation in source code is included on the admin site as
  well.
- Localization infrastructure is introduced to permit translation (currently
  Danish is only supported locale).
- Creative Commons Attribution-ShareAlike license has been added for
  the documentation.
- bibos-client has been changed to support wireless networks.
- System now supports fixed gateway/proxy configured by IP address, not just
  auto-detection.
- Computers may be deleted from the admin system.
- Only superadmins may edit global scripts.

Executive summary:

- Status moves from "beta" to "production".


Version 2.0.2, July 12, 2013
----------------------------

New in this version:

- Everything is functional now
- Status moves from "mockup" to beta

