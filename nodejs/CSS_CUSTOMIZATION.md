# Customizing styles for OS2BorgerPC admin_site

OS2BorgerPC admin_site styles are based on a customized Bootstrap v5 build.

This is a guideline for further customizing the site.

## Step 0: Install dependencies

First off, you'll need to install the NodeJS dependencies to build Bootstrap.
**You need only do this once.**
From [nodejs/](./) directory, install dependencies.
(Assuming you have [NodeJS](https://nodejs.org/en/) and [npm](https://www.npmjs.com/) installed.)
Use Node.js 24, as in the Docker frontend image; Sass 1.109.0 requires Node.js 20.19.0 or newer.
```
$ npm install
```
This also installs the Bootstrap base styles, which you'll customize.
Sass currently reports deprecation warnings for `@import` and global functions used by
the stylesheets and Bootstrap. These warnings do not prevent the build.

## Step 1: Edit SCSS

[nodejs/src/](./src) contains the customized SASS styles.
Add or edit styles in the files contained here.
If you add a new `.scss` file, be sure to import it into [custom.scss](./src/custom.scss)

Be sure to look into [_variables.scss](./src/_variables.scss). The SASS variables in this file are used to tweak Bootstrap variables in a standardized way.
We highly encourage you to start any attempt at customization by just tweaking the variables. [Read more about default variables in the Bootstrap docs.](https://getbootstrap.com/docs/5.3/customize/sass/#variable-defaults)

## Step 2: Build CSS

From [nodejs/](./) directory, run the npm `build-for-dev` script.

```
$ npm run build-for-dev
```
This compiles the base Bootstrap styles and your custom styles into a `bootstrap.css` file that is stored in the [static/css](../admin_site/static/css/bootstrap.css).

You should be able to run the admin site application in a browser and see your changes.

Note: `npm run build` only creates the file in [dist/css](dist/css/bootstrap.css), which is then picked up by Docker in its [Dockerfile](../docker/Dockerfile).
