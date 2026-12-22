// mcp-bridge-auto.jsx
// Auto-running MCP Bridge panel for After Effects
// After Effects MCP Plus: a modified version of DaxPerera/after-effects-mcp with footage editing commands added.

// Remove #include directives as we define functions below
/*
#include "createComposition.jsx"
#include "createTextLayer.jsx"
#include "createShapeLayer.jsx"
#include "createSolidLayer.jsx"
#include "setLayerProperties.jsx"
*/

// --- Function Definitions ---

// --- createComposition (from createComposition.jsx) --- 
function createComposition(args) {
    try {
        var name = args.name || "New Composition";
        var width = parseInt(args.width) || 1920;
        var height = parseInt(args.height) || 1080;
        var pixelAspect = parseFloat(args.pixelAspect) || 1.0;
        var duration = parseFloat(args.duration) || 10.0;
        var frameRate = parseFloat(args.frameRate) || 30.0;
        var bgColor = args.backgroundColor ? [args.backgroundColor.r/255, args.backgroundColor.g/255, args.backgroundColor.b/255] : [0, 0, 0];
        var newComp = app.project.items.addComp(name, width, height, pixelAspect, duration, frameRate);
        if (args.backgroundColor) {
            newComp.bgColor = bgColor;
        }
        return JSON.stringify({
            status: "success", message: "Composition created successfully",
            composition: { name: newComp.name, id: newComp.id, width: newComp.width, height: newComp.height, pixelAspect: newComp.pixelAspect, duration: newComp.duration, frameRate: newComp.frameRate, bgColor: newComp.bgColor }
        }, null, 2);
    } catch (error) {
        return JSON.stringify({ status: "error", message: error.toString() }, null, 2);
    }
}

// --- createTextLayer (from createTextLayer.jsx) ---
function createTextLayer(args) {
    try {
        var compName = args.compName || "";
        var text = args.text || "Text Layer";
        var position = args.position || [960, 540]; 
        var fontSize = args.fontSize || 72;
        var color = args.color || [1, 1, 1]; 
        var startTime = args.startTime || 0;
        var duration = args.duration || 5; 
        var fontFamily = args.fontFamily || "Arial";
        var alignment = args.alignment || "center"; 
        var comp = null;
        for (var i = 1; i <= app.project.numItems; i++) {
            var item = app.project.item(i);
            if (item instanceof CompItem && item.name === compName) { comp = item; break; }
        }
        if (!comp) {
            if (app.project.activeItem instanceof CompItem) { comp = app.project.activeItem; } 
            else { throw new Error("No composition found with name '" + compName + "' and no active composition"); }
        }
        var textLayer = comp.layers.addText(text);
        var textProp = textLayer.property("ADBE Text Properties").property("ADBE Text Document");
        var textDocument = textProp.value;
        textDocument.fontSize = fontSize;
        textDocument.fillColor = color;
        textDocument.font = fontFamily;
        if (alignment === "left") { textDocument.justification = ParagraphJustification.LEFT_JUSTIFY; } 
        else if (alignment === "center") { textDocument.justification = ParagraphJustification.CENTER_JUSTIFY; } 
        else if (alignment === "right") { textDocument.justification = ParagraphJustification.RIGHT_JUSTIFY; }
        textProp.setValue(textDocument);
        textLayer.property("Position").setValue(position);
        textLayer.startTime = startTime;
        if (duration > 0) { textLayer.outPoint = startTime + duration; }
        return JSON.stringify({
            status: "success", message: "Text layer created successfully",
            layer: { name: textLayer.name, index: textLayer.index, type: "text", inPoint: textLayer.inPoint, outPoint: textLayer.outPoint, position: textLayer.property("Position").value }
        }, null, 2);
    } catch (error) {
        return JSON.stringify({ status: "error", message: error.toString() }, null, 2);
    }
}

// --- createShapeLayer (from createShapeLayer.jsx) --- 
function createShapeLayer(args) {
    try {
        var compName = args.compName || "";
        var shapeType = args.shapeType || "rectangle"; 
        var position = args.position || [960, 540]; 
        var size = args.size || [200, 200]; 
        var fillColor = args.fillColor || [1, 0, 0]; 
        var strokeColor = args.strokeColor || [0, 0, 0]; 
        var strokeWidth = args.strokeWidth || 0; 
        var startTime = args.startTime || 0;
        var duration = args.duration || 5; 
        var name = args.name || "Shape Layer";
        var points = args.points || 5; 
        var comp = null;
        for (var i = 1; i <= app.project.numItems; i++) {
            var item = app.project.item(i);
            if (item instanceof CompItem && item.name === compName) { comp = item; break; }
        }
        if (!comp) {
            if (app.project.activeItem instanceof CompItem) { comp = app.project.activeItem; } 
            else { throw new Error("No composition found with name '" + compName + "' and no active composition"); }
        }
        var shapeLayer = comp.layers.addShape();
        shapeLayer.name = name;
        var contents = shapeLayer.property("Contents"); 
        var shapeGroup = contents.addProperty("ADBE Vector Group");
        var groupContents = shapeGroup.property("Contents"); 
        var shapePathProperty;
        if (shapeType === "rectangle") {
            shapePathProperty = groupContents.addProperty("ADBE Vector Shape - Rect");
            shapePathProperty.property("Size").setValue(size);
        } else if (shapeType === "ellipse") {
            shapePathProperty = groupContents.addProperty("ADBE Vector Shape - Ellipse");
            shapePathProperty.property("Size").setValue(size);
        } else if (shapeType === "polygon" || shapeType === "star") { 
            shapePathProperty = groupContents.addProperty("ADBE Vector Shape - Star");
            shapePathProperty.property("Type").setValue(shapeType === "polygon" ? 1 : 2); 
            shapePathProperty.property("Points").setValue(points);
            shapePathProperty.property("Outer Radius").setValue(size[0] / 2);
            if (shapeType === "star") { shapePathProperty.property("Inner Radius").setValue(size[0] / 3); }
        }
        var fill = groupContents.addProperty("ADBE Vector Graphic - Fill");
        fill.property("Color").setValue(fillColor);
        fill.property("Opacity").setValue(100);
        if (strokeWidth > 0) {
            var stroke = groupContents.addProperty("ADBE Vector Graphic - Stroke");
            stroke.property("Color").setValue(strokeColor);
            stroke.property("Stroke Width").setValue(strokeWidth);
            stroke.property("Opacity").setValue(100);
        }
        shapeLayer.property("Position").setValue(position);
        shapeLayer.startTime = startTime;
        if (duration > 0) { shapeLayer.outPoint = startTime + duration; }
        return JSON.stringify({
            status: "success", message: "Shape layer created successfully",
            layer: { name: shapeLayer.name, index: shapeLayer.index, type: "shape", shapeType: shapeType, inPoint: shapeLayer.inPoint, outPoint: shapeLayer.outPoint, position: shapeLayer.property("Position").value }
        }, null, 2);
    } catch (error) {
        return JSON.stringify({ status: "error", message: error.toString() }, null, 2);
    }
}

// --- createCamera ---
function createCamera(args) {
    try {
        var compName = args.compName || "";
        var name = args.name || "Camera";
        var zoom = args.zoom || 1777.78; // Default ~50mm equivalent
        var position = args.position; // Optional [x, y, z]
        var pointOfInterest = args.pointOfInterest; // Optional [x, y, z]
        var oneNode = args.oneNode || false; // If true, create a one-node camera (no point of interest)

        var comp = null;
        for (var i = 1; i <= app.project.numItems; i++) {
            var item = app.project.item(i);
            if (item instanceof CompItem && item.name === compName) { comp = item; break; }
        }
        if (!comp) {
            if (app.project.activeItem instanceof CompItem) { comp = app.project.activeItem; }
            else { throw new Error("No composition found with name '" + compName + "' and no active composition"); }
        }

        var centerPoint = [comp.width / 2, comp.height / 2];
        var cameraLayer = comp.layers.addCamera(name, centerPoint);
        cameraLayer.property("Camera Options").property("Zoom").setValue(zoom);

        if (oneNode) {
            cameraLayer.autoOrient = AutoOrientType.NO_AUTO_ORIENT;
        }

        if (position !== undefined && position !== null) {
            cameraLayer.property("Position").setValue(position);
        }

        if (pointOfInterest !== undefined && pointOfInterest !== null && !oneNode) {
            cameraLayer.property("Point of Interest").setValue(pointOfInterest);
        }

        var result = {
            name: cameraLayer.name,
            index: cameraLayer.index,
            zoom: cameraLayer.property("Camera Options").property("Zoom").value,
            position: cameraLayer.property("Position").value,
            oneNode: oneNode
        };
        if (!oneNode) {
            result.pointOfInterest = cameraLayer.property("Point of Interest").value;
        }

        return JSON.stringify({
            status: "success",
            message: "Camera created successfully",
            layer: result
        }, null, 2);
    } catch (error) {
        return JSON.stringify({ status: "error", message: error.toString() }, null, 2);
    }
}

// --- duplicateLayer ---
function duplicateLayer(args) {
    try {
        var compName = args.compName || "";
        var layerIndex = args.layerIndex;
        var layerName = args.layerName || "";
        var newName = args.newName; // optional rename

        var comp = null;
        for (var i = 1; i <= app.project.numItems; i++) {
            var item = app.project.item(i);
            if (item instanceof CompItem && item.name === compName) { comp = item; break; }
        }
        if (!comp) {
            if (app.project.activeItem instanceof CompItem) { comp = app.project.activeItem; }
            else { throw new Error("No composition found with name '" + compName + "' and no active composition"); }
        }

        var layer = null;
        if (layerIndex !== undefined && layerIndex !== null) {
            if (layerIndex > 0 && layerIndex <= comp.numLayers) { layer = comp.layer(layerIndex); }
            else { throw new Error("Layer index out of bounds: " + layerIndex); }
        } else if (layerName) {
            for (var j = 1; j <= comp.numLayers; j++) {
                if (comp.layer(j).name === layerName) { layer = comp.layer(j); break; }
            }
        }
        if (!layer) { throw new Error("Layer not found: " + (layerName || "index " + layerIndex)); }

        var newLayer = layer.duplicate();
        if (newName) { newLayer.name = newName; }

        return JSON.stringify({
            status: "success",
            message: "Layer duplicated successfully",
            original: { name: layer.name, index: layer.index },
            duplicate: { name: newLayer.name, index: newLayer.index }
        }, null, 2);
    } catch (error) {
        return JSON.stringify({ status: "error", message: error.toString() }, null, 2);
    }
}

// --- deleteLayer ---
function deleteLayer(args) {
    try {
        var compName = args.compName || "";
        var layerIndex = args.layerIndex;
        var layerName = args.layerName || "";

        var comp = null;
        for (var i = 1; i <= app.project.numItems; i++) {
            var item = app.project.item(i);
            if (item instanceof CompItem && item.name === compName) { comp = item; break; }
        }
        if (!comp) {
            if (app.project.activeItem instanceof CompItem) { comp = app.project.activeItem; }
            else { throw new Error("No composition found with name '" + compName + "' and no active composition"); }
        }

        var layer = null;
        if (layerIndex !== undefined && layerIndex !== null) {
            if (layerIndex > 0 && layerIndex <= comp.numLayers) { layer = comp.layer(layerIndex); }
            else { throw new Error("Layer index out of bounds: " + layerIndex); }
        } else if (layerName) {
            for (var j = 1; j <= comp.numLayers; j++) {
                if (comp.layer(j).name === layerName) { layer = comp.layer(j); break; }
            }
        }
        if (!layer) { throw new Error("Layer not found: " + (layerName || "index " + layerIndex)); }

        var deletedName = layer.name;
        var deletedIndex = layer.index;
        layer.remove();

        return JSON.stringify({
            status: "success",
            message: "Layer deleted successfully",
            deleted: { name: deletedName, index: deletedIndex }
        }, null, 2);
    } catch (error) {
        return JSON.stringify({ status: "error", message: error.toString() }, null, 2);
    }
}

// --- setLayerMask: create or modify a mask on a layer ---
function setLayerMask(args) {
    try {
        var compName = args.compName || "";
        var layerIndex = args.layerIndex;
        var layerName = args.layerName || "";
        var maskIndex = args.maskIndex; // optional — if provided, modify existing mask
        var maskPath = args.maskPath; // array of [x, y] points defining the mask shape
        var maskRect = args.maskRect; // shorthand: {top, left, width, height} for rectangular masks
        var maskMode = args.maskMode || "add"; // "add", "subtract", "intersect", "none"
        var maskFeather = args.maskFeather; // optional [x, y] feather
        var maskOpacity = args.maskOpacity; // optional 0-100
        var maskExpansion = args.maskExpansion; // optional pixels
        var maskName = args.maskName; // optional rename

        var comp = null;
        for (var i = 1; i <= app.project.numItems; i++) {
            var item = app.project.item(i);
            if (item instanceof CompItem && item.name === compName) { comp = item; break; }
        }
        if (!comp) {
            if (app.project.activeItem instanceof CompItem) { comp = app.project.activeItem; }
            else { throw new Error("No composition found with name '" + compName + "' and no active composition"); }
        }

        var layer = null;
        if (layerIndex !== undefined && layerIndex !== null) {
            if (layerIndex > 0 && layerIndex <= comp.numLayers) { layer = comp.layer(layerIndex); }
            else { throw new Error("Layer index out of bounds: " + layerIndex); }
        } else if (layerName) {
            for (var j = 1; j <= comp.numLayers; j++) {
                if (comp.layer(j).name === layerName) { layer = comp.layer(j); break; }
            }
        }
        if (!layer) { throw new Error("Layer not found: " + (layerName || "index " + layerIndex)); }

        // Build the mask shape
        var shapePoints = [];
        if (maskRect) {
            // Rectangle shorthand
            var t = maskRect.top || 0;
            var l = maskRect.left || 0;
            var w = maskRect.width || comp.width;
            var h = maskRect.height || comp.height;
            shapePoints = [[l, t], [l + w, t], [l + w, t + h], [l, t + h]];
        } else if (maskPath && maskPath.length >= 3) {
            shapePoints = maskPath;
        } else {
            throw new Error("Must provide either maskRect or maskPath with at least 3 points");
        }

        // Create the shape object
        var myShape = new Shape();
        var vertices = [];
        for (var p = 0; p < shapePoints.length; p++) {
            vertices.push(shapePoints[p]);
        }
        myShape.vertices = vertices;
        myShape.closed = true;

        var changed = [];
        var mask;

        if (maskIndex !== undefined && maskIndex !== null) {
            // Modify existing mask
            if (maskIndex > 0 && maskIndex <= layer.property("Masks").numProperties) {
                mask = layer.property("Masks").property(maskIndex);
            } else {
                throw new Error("Mask index out of bounds: " + maskIndex);
            }
            mask.property("Mask Path").setValue(myShape);
            changed.push("maskPath");
        } else {
            // Create new mask
            mask = layer.property("Masks").addProperty("Mask");
            mask.property("Mask Path").setValue(myShape);
            changed.push("newMask");
        }

        // Set mask mode
        var modes = {
            "none": MaskMode.NONE,
            "add": MaskMode.ADD,
            "subtract": MaskMode.SUBTRACT,
            "intersect": MaskMode.INTERSECT,
            "lighten": MaskMode.LIGHTEN,
            "darken": MaskMode.DARKEN,
            "difference": MaskMode.DIFFERENCE
        };
        if (modes[maskMode] !== undefined) {
            mask.maskMode = modes[maskMode];
            changed.push("maskMode");
        }

        if (maskFeather !== undefined && maskFeather !== null) {
            mask.property("Mask Feather").setValue(maskFeather);
            changed.push("maskFeather");
        }
        if (maskOpacity !== undefined && maskOpacity !== null) {
            mask.property("Mask Opacity").setValue(maskOpacity);
            changed.push("maskOpacity");
        }
        if (maskExpansion !== undefined && maskExpansion !== null) {
            mask.property("Mask Expansion").setValue(maskExpansion);
            changed.push("maskExpansion");
        }
        if (maskName) {
            mask.name = maskName;
            changed.push("maskName");
        }

        return JSON.stringify({
            status: "success",
            message: "Mask set successfully",
            layer: { name: layer.name, index: layer.index },
            mask: {
                name: mask.name,
                index: mask.propertyIndex,
                mode: maskMode,
                changedProperties: changed
            }
        }, null, 2);
    } catch (error) {
        return JSON.stringify({ status: "error", message: error.toString() }, null, 2);
    }
}

// --- createSolidLayer (from createSolidLayer.jsx) ---
function createSolidLayer(args) {
    try {
        var compName = args.compName || "";
        var color = args.color || [1, 1, 1]; 
        var name = args.name || "Solid Layer";
        var position = args.position || [960, 540]; 
        var size = args.size; 
        var startTime = args.startTime || 0;
        var duration = args.duration || 5; 
        var isAdjustment = args.isAdjustment || false; 
        var comp = null;
        for (var i = 1; i <= app.project.numItems; i++) {
            var item = app.project.item(i);
            if (item instanceof CompItem && item.name === compName) { comp = item; break; }
        }
        if (!comp) {
            if (app.project.activeItem instanceof CompItem) { comp = app.project.activeItem; } 
            else { throw new Error("No composition found with name '" + compName + "' and no active composition"); }
        }
        if (!size) { size = [comp.width, comp.height]; }
        var solidLayer;
        if (isAdjustment) {
            solidLayer = comp.layers.addSolid([0, 0, 0], name, size[0], size[1], 1);
            solidLayer.adjustmentLayer = true;
        } else {
            solidLayer = comp.layers.addSolid(color, name, size[0], size[1], 1);
        }
        solidLayer.property("Position").setValue(position);
        solidLayer.startTime = startTime;
        if (duration > 0) { solidLayer.outPoint = startTime + duration; }
        return JSON.stringify({
            status: "success", message: isAdjustment ? "Adjustment layer created successfully" : "Solid layer created successfully",
            layer: { name: solidLayer.name, index: solidLayer.index, type: isAdjustment ? "adjustment" : "solid", inPoint: solidLayer.inPoint, outPoint: solidLayer.outPoint, position: solidLayer.property("Position").value, isAdjustment: solidLayer.adjustmentLayer }
        }, null, 2);
    } catch (error) {
        return JSON.stringify({ status: "error", message: error.toString() }, null, 2);
    }
}

// --- setLayerProperties (modified to handle text properties) ---
function setLayerProperties(args) {
    try {
        var compName = args.compName || "";
        var layerName = args.layerName || "";
        var layerIndex = args.layerIndex; 
        
        // General Properties
        var position = args.position; 
        var scale = args.scale; 
        var rotation = args.rotation; 
        var opacity = args.opacity; 
        var startTime = args.startTime; 
        var duration = args.duration; 

        // Text Specific Properties
        var textContent = args.text; // New: text content
        var fontFamily = args.fontFamily; // New: font family
        var fontSize = args.fontSize; // New: font size
        var fillColor = args.fillColor; // New: font color
        
        // Find the composition (same logic as before)
        var comp = null;
        for (var i = 1; i <= app.project.numItems; i++) {
            var item = app.project.item(i);
            if (item instanceof CompItem && item.name === compName) { comp = item; break; }
        }
        if (!comp) {
            if (app.project.activeItem instanceof CompItem) { comp = app.project.activeItem; } 
            else { throw new Error("No composition found with name '" + compName + "' and no active composition"); }
        }
        
        // Find the layer (same logic as before)
        var layer = null;
        if (layerIndex !== undefined && layerIndex !== null) {
            if (layerIndex > 0 && layerIndex <= comp.numLayers) { layer = comp.layer(layerIndex); } 
            else { throw new Error("Layer index out of bounds: " + layerIndex); }
        } else if (layerName) {
            for (var j = 1; j <= comp.numLayers; j++) {
                if (comp.layer(j).name === layerName) { layer = comp.layer(j); break; }
            }
        }
        if (!layer) { throw new Error("Layer not found: " + (layerName || "index " + layerIndex)); }
        
        var changedProperties = [];
        var textDocumentChanged = false;
        var textProp = null;
        var textDocument = null;

        // --- Text Property Handling ---
        if (layer instanceof TextLayer && (textContent !== undefined || fontFamily !== undefined || fontSize !== undefined || fillColor !== undefined)) {
            var sourceTextProp = layer.property("Source Text");
            if (sourceTextProp && sourceTextProp.value) {
                var currentTextDocument = sourceTextProp.value; // Get the current value
                var updated = false;

                if (textContent !== undefined && textContent !== null && currentTextDocument.text !== textContent) {
                    currentTextDocument.text = textContent;
                    changedProperties.push("text");
                    updated = true;
                }
                if (fontFamily !== undefined && fontFamily !== null && currentTextDocument.font !== fontFamily) {
                    // Add basic validation/logging for font existence if needed
                    // try { app.fonts.findFont(fontFamily); } catch (e) { logToPanel("Warning: Font '"+fontFamily+"' might not be installed."); }
                    currentTextDocument.font = fontFamily;
                    changedProperties.push("fontFamily");
                    updated = true;
                }
                if (fontSize !== undefined && fontSize !== null && currentTextDocument.fontSize !== fontSize) {
                    currentTextDocument.fontSize = fontSize;
                    changedProperties.push("fontSize");
                    updated = true;
                }
                // Comparing colors needs care due to potential floating point inaccuracies if set via UI
                // Simple comparison for now
                if (fillColor !== undefined && fillColor !== null && 
                    (currentTextDocument.fillColor[0] !== fillColor[0] || 
                     currentTextDocument.fillColor[1] !== fillColor[1] || 
                     currentTextDocument.fillColor[2] !== fillColor[2])) {
                    currentTextDocument.fillColor = fillColor;
                    changedProperties.push("fillColor");
                    updated = true;
                }

                // Only set the value if something actually changed
                if (updated) {
                    try {
                        sourceTextProp.setValue(currentTextDocument);
                        logToPanel("Applied changes to Text Document for layer: " + layer.name);
                    } catch (e) {
                        logToPanel("ERROR applying Text Document changes: " + e.toString());
                        // Decide if we should throw or just log the error for text properties
                        // For now, just log, other properties might still succeed
                    }
                }
                 // Store the potentially updated document for the return value
                 textDocument = currentTextDocument; 

            } else {
                logToPanel("Warning: Could not access Source Text property for layer: " + layer.name);
            }
        }

        // --- Enabled/Visible ---
        var enabled = args.enabled;
        if (enabled !== undefined && enabled !== null) { layer.enabled = !!enabled; changedProperties.push("enabled"); }

        // --- Blend Mode ---
        var blendMode = args.blendMode;
        if (blendMode !== undefined && blendMode !== null) {
            var modes = {
                "normal": BlendingMode.NORMAL,
                "add": BlendingMode.ADD,
                "multiply": BlendingMode.MULTIPLY,
                "screen": BlendingMode.SCREEN,
                "overlay": BlendingMode.OVERLAY,
                "softLight": BlendingMode.SOFT_LIGHT,
                "hardLight": BlendingMode.HARD_LIGHT,
                "colorDodge": BlendingMode.COLOR_DODGE,
                "colorBurn": BlendingMode.COLOR_BURN,
                "darken": BlendingMode.DARKEN,
                "lighten": BlendingMode.LIGHTEN,
                "difference": BlendingMode.DIFFERENCE,
                "exclusion": BlendingMode.EXCLUSION,
                "hue": BlendingMode.HUE,
                "saturation": BlendingMode.SATURATION,
                "color": BlendingMode.COLOR,
                "luminosity": BlendingMode.LUMINOSITY
            };
            if (modes[blendMode] !== undefined) {
                layer.blendingMode = modes[blendMode];
                changedProperties.push("blendMode");
            }
        }

        // --- Track Matte ---
        var trackMatteType = args.trackMatteType;
        if (trackMatteType !== undefined && trackMatteType !== null) {
            // Values: "none", "alpha", "alphaInverted", "luma", "lumaInverted"
            var matteTypes = {
                "none": TrackMatteType.NO_TRACK_MATTE,
                "alpha": TrackMatteType.ALPHA,
                "alphaInverted": TrackMatteType.ALPHA_INVERTED,
                "luma": TrackMatteType.LUMA,
                "lumaInverted": TrackMatteType.LUMA_INVERTED
            };
            if (matteTypes[trackMatteType] !== undefined) {
                layer.trackMatteType = matteTypes[trackMatteType];
                changedProperties.push("trackMatteType");
            }
        }

        // --- General Property Handling ---
        var threeDLayer = args.threeDLayer;
        if (threeDLayer !== undefined && threeDLayer !== null) { layer.threeDLayer = !!threeDLayer; changedProperties.push("threeDLayer"); }
        if (position !== undefined && position !== null) {
            var posProp = layer.property("Position");
            if (posProp.numKeys > 0) { while (posProp.numKeys > 0) { posProp.removeKey(1); } }
            posProp.setValue(position);
            changedProperties.push("position");
        }
        if (scale !== undefined && scale !== null) { layer.property("Scale").setValue(scale); changedProperties.push("scale"); }
        if (rotation !== undefined && rotation !== null) {
            if (layer.threeDLayer) { 
                // For 3D layers, Z rotation is often what's intended by a single value
                layer.property("Z Rotation").setValue(rotation);
            } else { 
                layer.property("Rotation").setValue(rotation); 
            }
            changedProperties.push("rotation");
        }
        if (opacity !== undefined && opacity !== null) { layer.property("Opacity").setValue(opacity); changedProperties.push("opacity"); }
        if (startTime !== undefined && startTime !== null) { layer.startTime = startTime; changedProperties.push("startTime"); }
        if (duration !== undefined && duration !== null && duration > 0) {
            var actualStartTime = (startTime !== undefined && startTime !== null) ? startTime : layer.startTime;
            layer.outPoint = actualStartTime + duration;
            changedProperties.push("duration");
        }

        // Return success with updated layer details (including text if changed)
        var returnLayerInfo = {
            name: layer.name,
            index: layer.index,
            threeDLayer: layer.threeDLayer,
            position: layer.property("Position").value,
            scale: layer.property("Scale").value,
            rotation: layer.threeDLayer ? layer.property("Z Rotation").value : layer.property("Rotation").value, // Return appropriate rotation
            opacity: layer.property("Opacity").value,
            inPoint: layer.inPoint,
            outPoint: layer.outPoint,
            changedProperties: changedProperties
        };
        // Add text properties to the return object if it was a text layer
        if (layer instanceof TextLayer && textDocument) {
            returnLayerInfo.text = textDocument.text;
            returnLayerInfo.fontFamily = textDocument.font;
            returnLayerInfo.fontSize = textDocument.fontSize;
            returnLayerInfo.fillColor = textDocument.fillColor;
        }

        // *** ADDED LOGGING HERE ***
        logToPanel("Final check before return:");
        logToPanel("  Changed Properties: " + changedProperties.join(", "));
        logToPanel("  Return Layer Info Font: " + (returnLayerInfo.fontFamily || "N/A")); 
        logToPanel("  TextDocument Font: " + (textDocument ? textDocument.font : "N/A"));

        return JSON.stringify({
            status: "success", message: "Layer properties updated successfully",
            layer: returnLayerInfo
        }, null, 2);
    } catch (error) {
        // Error handling remains similar, but add more specific checks if needed
        return JSON.stringify({ status: "error", message: error.toString() }, null, 2);
    }
}

// --- batchSetLayerProperties: apply properties to multiple layers in one call ---
function batchSetLayerProperties(args) {
    try {
        var compName = args.compName || "";
        var operations = args.operations; // Array of {layerIndex, threeDLayer, position, scale, rotation, opacity, ...}

        if (!operations || !operations.length) {
            throw new Error("No operations provided. Pass an array of {layerIndex, ...properties}");
        }

        var comp = null;
        for (var i = 1; i <= app.project.numItems; i++) {
            var item = app.project.item(i);
            if (item instanceof CompItem && item.name === compName) { comp = item; break; }
        }
        if (!comp) {
            if (app.project.activeItem instanceof CompItem) { comp = app.project.activeItem; }
            else { throw new Error("No composition found with name '" + compName + "' and no active composition"); }
        }

        var results = [];
        for (var o = 0; o < operations.length; o++) {
            var op = operations[o];
            var layer = null;
            if (op.layerIndex !== undefined && op.layerIndex !== null) {
                if (op.layerIndex > 0 && op.layerIndex <= comp.numLayers) { layer = comp.layer(op.layerIndex); }
                else { results.push({ layerIndex: op.layerIndex, status: "error", message: "Layer index out of bounds" }); continue; }
            } else if (op.layerName) {
                for (var j = 1; j <= comp.numLayers; j++) {
                    if (comp.layer(j).name === op.layerName) { layer = comp.layer(j); break; }
                }
            }
            if (!layer) { results.push({ layerIndex: op.layerIndex, layerName: op.layerName, status: "error", message: "Layer not found" }); continue; }

            var changed = [];
            if (op.threeDLayer !== undefined && op.threeDLayer !== null) { layer.threeDLayer = !!op.threeDLayer; changed.push("threeDLayer"); }
            if (op.position !== undefined && op.position !== null) {
                var posProp = layer.property("Position");
                if (posProp.numKeys > 0) {
                    while (posProp.numKeys > 0) { posProp.removeKey(1); }
                }
                posProp.setValue(op.position);
                changed.push("position");
            }
            if (op.scale !== undefined && op.scale !== null) { layer.property("Scale").setValue(op.scale); changed.push("scale"); }
            if (op.rotation !== undefined && op.rotation !== null) {
                if (layer.threeDLayer) { layer.property("Z Rotation").setValue(op.rotation); }
                else { layer.property("Rotation").setValue(op.rotation); }
                changed.push("rotation");
            }
            if (op.opacity !== undefined && op.opacity !== null) { layer.property("Opacity").setValue(op.opacity); changed.push("opacity"); }
            if (op.blendMode !== undefined && op.blendMode !== null) {
                var bModes = {"normal":BlendingMode.NORMAL,"add":BlendingMode.ADD,"multiply":BlendingMode.MULTIPLY,"screen":BlendingMode.SCREEN,"overlay":BlendingMode.OVERLAY,"softLight":BlendingMode.SOFT_LIGHT,"hardLight":BlendingMode.HARD_LIGHT,"darken":BlendingMode.DARKEN,"lighten":BlendingMode.LIGHTEN,"difference":BlendingMode.DIFFERENCE};
                if (bModes[op.blendMode] !== undefined) { layer.blendingMode = bModes[op.blendMode]; changed.push("blendMode"); }
            }
            if (op.startTime !== undefined && op.startTime !== null) { layer.startTime = op.startTime; changed.push("startTime"); }
            if (op.outPoint !== undefined && op.outPoint !== null) { layer.outPoint = op.outPoint; changed.push("outPoint"); }

            results.push({
                layerIndex: layer.index,
                name: layer.name,
                status: "success",
                threeDLayer: layer.threeDLayer,
                position: layer.property("Position").value,
                changedProperties: changed
            });
        }

        return JSON.stringify({ status: "success", results: results }, null, 2);
    } catch (error) {
        return JSON.stringify({ status: "error", message: error.toString() }, null, 2);
    }
}

/**
 * Sets a keyframe for a specific property on a layer.
 * Indices are 1-based for After Effects collections.
 * @param {number} compIndex - The index of the composition (1-based).
 * @param {number} layerIndex - The index of the layer within the composition (1-based).
 * @param {string} propertyName - The name of the property (e.g., "Position", "Scale", "Rotation", "Opacity").
 * @param {number} timeInSeconds - The time (in seconds) for the keyframe.
 * @param {any} value - The value for the keyframe (e.g., [x, y] for Position, [w, h] for Scale, angle for Rotation, percentage for Opacity).
 * @returns {string} JSON string indicating success or error.
 */
function setLayerKeyframe(compIndex, layerIndex, propertyName, timeInSeconds, value) {
    try {
        // Use 1-based indices as per After Effects API
        var comp = app.project.items[compIndex];
        if (!comp || !(comp instanceof CompItem)) {
            return JSON.stringify({ success: false, message: "Composition not found at index " + compIndex });
        }
        var layer = comp.layers[layerIndex];
        if (!layer) {
            return JSON.stringify({ success: false, message: "Layer not found at index " + layerIndex + " in composition '" + comp.name + "'"});
        }

        var transformGroup = layer.property("Transform");
        if (!transformGroup) {
             return JSON.stringify({ success: false, message: "Transform properties not found for layer '" + layer.name + "' (type: " + layer.matchName + ")." });
        }

        var property = transformGroup.property(propertyName);
        if (!property) {
            // Check other common property groups if not in Transform
             if (layer.property("Effects") && layer.property("Effects").property(propertyName)) {
                 property = layer.property("Effects").property(propertyName);
             } else if (layer.property("Text") && layer.property("Text").property(propertyName)) {
                 property = layer.property("Text").property(propertyName);
            } // Add more groups if needed (e.g., Masks, Shapes)

            if (!property) {
                 return JSON.stringify({ success: false, message: "Property '" + propertyName + "' not found on layer '" + layer.name + "'." });
            }
        }


        // Ensure the property can be keyframed
        if (!property.canVaryOverTime) {
             return JSON.stringify({ success: false, message: "Property '" + propertyName + "' cannot be keyframed." });
        }

        // Make sure the property is enabled for keyframing
        if (property.numKeys === 0 && !property.isTimeVarying) {
             property.setValueAtTime(comp.time, property.value); // Set initial keyframe if none exist
        }


        property.setValueAtTime(timeInSeconds, value);

        return JSON.stringify({ success: true, message: "Keyframe set for '" + propertyName + "' on layer '" + layer.name + "' at " + timeInSeconds + "s." });
    } catch (e) {
        return JSON.stringify({ success: false, message: "Error setting keyframe: " + e.toString() + " (Line: " + e.line + ")" });
    }
}


/**
 * Sets an expression for a specific property on a layer.
 * @param {number} compIndex - The index of the composition (1-based).
 * @param {number} layerIndex - The index of the layer within the composition (1-based).
 * @param {string} propertyName - The name of the property (e.g., "Position", "Scale", "Rotation", "Opacity").
 * @param {string} expressionString - The JavaScript expression string. Use "" to remove expression.
 * @returns {string} JSON string indicating success or error.
 */
function setLayerExpression(compIndex, layerIndex, propertyName, expressionString) {
    try {
         // Adjust indices to be 0-based for ExtendScript arrays
        var comp = app.project.items[compIndex];
         if (!comp || !(comp instanceof CompItem)) {
            return JSON.stringify({ success: false, message: "Composition not found at index " + compIndex });
        }
        var layer = comp.layers[layerIndex];
         if (!layer) {
            return JSON.stringify({ success: false, message: "Layer not found at index " + layerIndex + " in composition '" + comp.name + "'"});
        }

        var transformGroup = layer.property("Transform");
         if (!transformGroup) {
             // Allow expressions on non-transformable layers if property exists elsewhere
             // return JSON.stringify({ success: false, message: "Transform properties not found for layer '" + layer.name + "' (type: " + layer.matchName + ")." });
        }

        var property = transformGroup ? transformGroup.property(propertyName) : null;
         if (!property) {
            // Check other common property groups if not in Transform
             if (layer.property("Effects") && layer.property("Effects").property(propertyName)) {
                 property = layer.property("Effects").property(propertyName);
             } else if (layer.property("Text") && layer.property("Text").property(propertyName)) {
                 property = layer.property("Text").property(propertyName);
             }

            // Search inside individual effects for sub-properties
            if (!property && layer.property("Effects")) {
                var effects = layer.property("Effects");
                for (var ei = 1; ei <= effects.numProperties; ei++) {
                    var eff = effects.property(ei);
                    try {
                        var subProp = eff.property(propertyName);
                        if (subProp) { property = subProp; break; }
                    } catch (e2) {}
                }
            }

            if (!property) {
                 return JSON.stringify({ success: false, message: "Property '" + propertyName + "' not found on layer '" + layer.name + "'." });
            }
        }

        if (!property.canSetExpression) {
            return JSON.stringify({ success: false, message: "Property '" + propertyName + "' does not support expressions." });
        }

        property.expression = expressionString;

        var action = expressionString === "" ? "removed" : "set";
        return JSON.stringify({ success: true, message: "Expression " + action + " for '" + propertyName + "' on layer '" + layer.name + "'." });
    } catch (e) {
        return JSON.stringify({ success: false, message: "Error setting expression: " + e.toString() + " (Line: " + e.line + ")" });
    }
}

// --- applyEffect (from applyEffect.jsx) ---
function applyEffect(args) {
    try {
        // Extract parameters
        var compIndex = args.compIndex || 1; // Default to first comp
        var layerIndex = args.layerIndex || 1; // Default to first layer
        var effectName = args.effectName; // Name of the effect to apply
        var effectMatchName = args.effectMatchName; // After Effects internal name (more reliable)
        var effectCategory = args.effectCategory || ""; // Optional category for filtering
        var presetPath = args.presetPath; // Optional path to an effect preset
        var effectSettings = args.effectSettings || {}; // Optional effect parameters
        
        if (!effectName && !effectMatchName && !presetPath) {
            throw new Error("You must specify either effectName, effectMatchName, or presetPath");
        }
        
        // Find the composition by index
        var comp = app.project.item(compIndex);
        if (!comp || !(comp instanceof CompItem)) {
            throw new Error("Composition not found at index " + compIndex);
        }
        
        // Find the layer by index
        var layer = comp.layer(layerIndex);
        if (!layer) {
            throw new Error("Layer not found at index " + layerIndex + " in composition '" + comp.name + "'");
        }
        
        var effectResult;
        
        // Apply preset if a path is provided
        if (presetPath) {
            var presetFile = new File(presetPath);
            if (!presetFile.exists) {
                throw new Error("Effect preset file not found: " + presetPath);
            }
            
            // Apply the preset to the layer
            layer.applyPreset(presetFile);
            effectResult = {
                type: "preset",
                name: presetPath.split('/').pop().split('\\').pop(),
                applied: true
            };
        }
        // Apply effect by match name (more reliable method)
        else if (effectMatchName) {
            var effect = layer.Effects.addProperty(effectMatchName);
            effectResult = {
                type: "effect",
                name: effect.name,
                matchName: effect.matchName,
                index: effect.propertyIndex
            };
            
            // Apply settings if provided
            applyEffectSettings(effect, effectSettings);
        }
        // Apply effect by display name
        else {
            // Get the effect from the Effect menu
            var effect = layer.Effects.addProperty(effectName);
            effectResult = {
                type: "effect",
                name: effect.name,
                matchName: effect.matchName,
                index: effect.propertyIndex
            };
            
            // Apply settings if provided
            applyEffectSettings(effect, effectSettings);
        }
        
        return JSON.stringify({
            status: "success",
            message: "Effect applied successfully",
            effect: effectResult,
            layer: {
                name: layer.name,
                index: layerIndex
            },
            composition: {
                name: comp.name,
                index: compIndex
            }
        }, null, 2);
    } catch (error) {
        return JSON.stringify({
            status: "error",
            message: error.toString()
        }, null, 2);
    }
}

// Helper function to apply effect settings
function applyEffectSettings(effect, settings) {
    // Skip if no settings are provided
    if (!settings) return;
    var hasKeys = false;
    for (var k in settings) { if (settings.hasOwnProperty(k)) { hasKeys = true; break; } }
    if (!hasKeys) return;
    
    // Iterate through all provided settings
    for (var propName in settings) {
        if (settings.hasOwnProperty(propName)) {
            try {
                // Find the property in the effect
                var property = null;
                
                // Try direct property access first
                try {
                    property = effect.property(propName);
                } catch (e) {
                    // If direct access fails, search through all properties
                    for (var i = 1; i <= effect.numProperties; i++) {
                        var prop = effect.property(i);
                        if (prop.name === propName) {
                            property = prop;
                            break;
                        }
                    }
                }
                
                // Set the property value if found
                if (property && property.setValue) {
                    property.setValue(settings[propName]);
                }
            } catch (e) {
                // Log error but continue with other properties
                $.writeln("Error setting effect property '" + propName + "': " + e.toString());
            }
        }
    }
}

// --- applyEffectTemplate (from applyEffectTemplate.jsx) ---
function applyEffectTemplate(args) {
    try {
        // Extract parameters
        var compIndex = args.compIndex || 1; // Default to first comp
        var layerIndex = args.layerIndex || 1; // Default to first layer
        var templateName = args.templateName; // Name of the template to apply
        var customSettings = args.customSettings || {}; // Optional customizations
        
        if (!templateName) {
            throw new Error("You must specify a templateName");
        }
        
        // Find the composition by index
        var comp = app.project.item(compIndex);
        if (!comp || !(comp instanceof CompItem)) {
            throw new Error("Composition not found at index " + compIndex);
        }
        
        // Find the layer by index
        var layer = comp.layer(layerIndex);
        if (!layer) {
            throw new Error("Layer not found at index " + layerIndex + " in composition '" + comp.name + "'");
        }
        
        // Template definitions
        var templates = {
            // Blur effects
            "gaussian-blur": {
                effectMatchName: "ADBE Gaussian Blur 2",
                settings: {
                    "Blurriness": customSettings.blurriness || 20
                }
            },
            "directional-blur": {
                effectMatchName: "ADBE Directional Blur",
                settings: {
                    "Direction": customSettings.direction || 0,
                    "Blur Length": customSettings.length || 10
                }
            },
            
            // Color correction effects
            "color-balance": {
                effectMatchName: "ADBE Color Balance (HLS)",
                settings: {
                    "Hue": customSettings.hue || 0,
                    "Lightness": customSettings.lightness || 0,
                    "Saturation": customSettings.saturation || 0
                }
            },
            "brightness-contrast": {
                effectMatchName: "ADBE Brightness & Contrast 2",
                settings: {
                    "Brightness": customSettings.brightness || 0,
                    "Contrast": customSettings.contrast || 0,
                    "Use Legacy": false
                }
            },
            "curves": {
                effectMatchName: "ADBE CurvesCustom",
                // Curves are complex and would need special handling
            },
            
            // Stylistic effects
            "glow": {
                effectMatchName: "ADBE Glow",
                settings: {
                    "Glow Threshold": customSettings.threshold || 50,
                    "Glow Radius": customSettings.radius || 15,
                    "Glow Intensity": customSettings.intensity || 1
                }
            },
            "drop-shadow": {
                effectMatchName: "ADBE Drop Shadow",
                settings: {
                    "Shadow Color": customSettings.color || [0, 0, 0, 1],
                    "Opacity": customSettings.opacity || 50,
                    "Direction": customSettings.direction || 135,
                    "Distance": customSettings.distance || 10,
                    "Softness": customSettings.softness || 10
                }
            },
            
            // Common effect chains
            "cinematic-look": {
                effects: [
                    {
                        effectMatchName: "ADBE CurvesCustom",
                        settings: {}
                    },
                    {
                        effectMatchName: "ADBE Vibrance",
                        settings: {
                            "Vibrance": 15,
                            "Saturation": -5
                        }
                    }
                ]
            },
            "text-pop": {
                effects: [
                    {
                        effectMatchName: "ADBE Drop Shadow",
                        settings: {
                            "Shadow Color": [0, 0, 0, 1],
                            "Opacity": 75,
                            "Distance": 5,
                            "Softness": 10
                        }
                    },
                    {
                        effectMatchName: "ADBE Glow",
                        settings: {
                            "Glow Threshold": 50,
                            "Glow Radius": 10,
                            "Glow Intensity": 1.5
                        }
                    }
                ]
            }
        };
        
        // Check if the requested template exists
        var template = templates[templateName];
        if (!template) {
            var availableTemplates = Object.keys(templates).join(", ");
            throw new Error("Template '" + templateName + "' not found. Available templates: " + availableTemplates);
        }
        
        var appliedEffects = [];
        
        // Apply single effect or multiple effects based on template structure
        if (template.effectMatchName) {
            // Single effect template
            var effect = layer.Effects.addProperty(template.effectMatchName);
            
            // Apply settings
            for (var propName in template.settings) {
                try {
                    var property = effect.property(propName);
                    if (property) {
                        property.setValue(template.settings[propName]);
                    }
                } catch (e) {
                    $.writeln("Warning: Could not set " + propName + " on effect " + effect.name + ": " + e);
                }
            }
            
            appliedEffects.push({
                name: effect.name,
                matchName: effect.matchName
            });
        } else if (template.effects) {
            // Multiple effects template
            for (var i = 0; i < template.effects.length; i++) {
                var effectData = template.effects[i];
                var effect = layer.Effects.addProperty(effectData.effectMatchName);
                
                // Apply settings
                for (var propName in effectData.settings) {
                    try {
                        var property = effect.property(propName);
                        if (property) {
                            property.setValue(effectData.settings[propName]);
                        }
                    } catch (e) {
                        $.writeln("Warning: Could not set " + propName + " on effect " + effect.name + ": " + e);
                    }
                }
                
                appliedEffects.push({
                    name: effect.name,
                    matchName: effect.matchName
                });
            }
        }
        
        return JSON.stringify({
            status: "success",
            message: "Effect template '" + templateName + "' applied successfully",
            appliedEffects: appliedEffects,
            layer: {
                name: layer.name,
                index: layerIndex
            },
            composition: {
                name: comp.name,
                index: compIndex
            }
        }, null, 2);
    } catch (error) {
        return JSON.stringify({
            status: "error",
            message: error.toString()
        }, null, 2);
    }
}

// --- End of Function Definitions ---

// --- Bridge test function to verify communication and effects application ---
function bridgeTestEffects(args) {
    try {
        var compIndex = (args && args.compIndex) ? args.compIndex : 1;
        var layerIndex = (args && args.layerIndex) ? args.layerIndex : 1;

        // Apply a light Gaussian Blur
        var blurRes = JSON.parse(applyEffect({
            compIndex: compIndex,
            layerIndex: layerIndex,
            effectMatchName: "ADBE Gaussian Blur 2",
            effectSettings: { "Blurriness": 5 }
        }));

        // Apply a simple drop shadow via template
        var shadowRes = JSON.parse(applyEffectTemplate({
            compIndex: compIndex,
            layerIndex: layerIndex,
            templateName: "drop-shadow"
        }));

        return JSON.stringify({
            status: "success",
            message: "Bridge test effects applied.",
            results: [blurRes, shadowRes]
        }, null, 2);
    } catch (e) {
        return JSON.stringify({ status: "error", message: e.toString() }, null, 2);
    }
}

// JSON polyfill for ExtendScript (when JSON is undefined)
if (typeof JSON === "undefined") {
    JSON = {};
}
if (typeof JSON.parse !== "function") {
    JSON.parse = function (text) {
        // Safe-ish fallback for trusted input (our own command file)
        return eval("(" + text + ")");
    };
}
if (typeof JSON.stringify !== "function") {
    (function () {
        function esc(str) {
            return (str + "")
                .replace(/\\/g, "\\\\")
                .replace(/"/g, '\\"')
                .replace(/\n/g, "\\n")
                .replace(/\r/g, "\\r")
                .replace(/\t/g, "\\t");
        }
        function toJSON(val) {
            if (val === null) return "null";
            var t = typeof val;
            if (t === "number" || t === "boolean") return String(val);
            if (t === "string") return '"' + esc(val) + '"';
            if (val instanceof Array) {
                var a = [];
                for (var i = 0; i < val.length; i++) a.push(toJSON(val[i]));
                return "[" + a.join(",") + "]";
            }
            if (t === "object") {
                var props = [];
                for (var k in val) {
                    if (val.hasOwnProperty(k) && typeof val[k] !== "function" && typeof val[k] !== "undefined") {
                        props.push('"' + esc(k) + '":' + toJSON(val[k]));
                    }
                }
                return "{" + props.join(",") + "}";
            }
            return "null";
        }
        JSON.stringify = function (value, _replacer, _space) {
            return toJSON(value);
        };
    })();
}

// Detect AE version (AE 2025 = version 25.x, AE 2026 = version 26.x)
var aeVersion = parseFloat(app.version);
var isAE2025OrLater = aeVersion >= 25.0;

// Always create a floating palette window for AE 2025+
var panel = new Window("palette", "MCP Bridge Auto (Plus)", undefined);
panel.orientation = "column";
panel.alignChildren = ["fill", "top"];
panel.spacing = 10;
panel.margins = 16;

// Status display
var statusText = panel.add("statictext", undefined, "Waiting for commands...");
statusText.alignment = ["fill", "top"];

// Add log area
var logPanel = panel.add("panel", undefined, "Command Log");
logPanel.orientation = "column";
logPanel.alignChildren = ["fill", "fill"];
var logText = logPanel.add("edittext", undefined, "", {multiline: true, readonly: true});
logText.preferredSize.height = 200;

// AE 2025 warning
if (isAE2025OrLater) {
    var warning = panel.add("statictext", undefined, "AE 2025+: Dockable panels are not supported. Floating window only.");
    warning.graphics.foregroundColor = warning.graphics.newPen(warning.graphics.PenType.SOLID_COLOR, [1,0.3,0,1], 1);
}

// Auto-run checkbox
var autoRunCheckbox = panel.add("checkbox", undefined, "Auto-run commands");
autoRunCheckbox.value = true;

// Check interval (ms)
var checkInterval = 500;
var currentRequestId = null;
var isChecking = false;

// Command file path - use Documents folder for reliable access
function getCommandFilePath() {
    var userFolder = Folder.myDocuments;
    var bridgeFolder = new Folder(userFolder.fsName + "/ae-mcp-bridge");
    if (!bridgeFolder.exists) {
        bridgeFolder.create();
    }
    return bridgeFolder.fsName + "/ae_command.json";
}

// Result file path - use Documents folder for reliable access
function getResultFilePath() {
    var userFolder = Folder.myDocuments;
    var bridgeFolder = new Folder(userFolder.fsName + "/ae-mcp-bridge");
    if (!bridgeFolder.exists) {
        bridgeFolder.create();
    }
    return bridgeFolder.fsName + "/ae_mcp_result.json";
}

// --- setCompositionProperties: set duration, frameRate, etc. on active or named comp ---
function setCompositionProperties(args) {
    try {
        var compName = args.compName || "";
        var comp = null;
        for (var i = 1; i <= app.project.numItems; i++) {
            var item = app.project.item(i);
            if (item instanceof CompItem && item.name === compName) { comp = item; break; }
        }
        if (!comp) {
            if (app.project.activeItem instanceof CompItem) { comp = app.project.activeItem; }
            else { throw new Error("No composition found with name '" + compName + "' and no active composition"); }
        }
        var changed = [];
        if (args.duration !== undefined && args.duration !== null) {
            comp.duration = args.duration; changed.push("duration");
            // keep the work area on the whole comp, so renders and previews cover the new length
            comp.workAreaStart = 0; comp.workAreaDuration = comp.duration; changed.push("workArea");
        }
        if (args.frameRate !== undefined && args.frameRate !== null) { comp.frameRate = args.frameRate; changed.push("frameRate"); }
        if (args.width !== undefined && args.width !== null && args.height !== undefined && args.height !== null) {
            comp.width = args.width; comp.height = args.height; changed.push("dimensions");
        }
        return JSON.stringify({
            status: "success",
            composition: { name: comp.name, duration: comp.duration, frameRate: comp.frameRate, width: comp.width, height: comp.height },
            changedProperties: changed
        }, null, 2);
    } catch (error) {
        return JSON.stringify({ status: "error", message: error.toString() }, null, 2);
    }
}

// Functions for each script type
function getProjectInfo() {
    var project = app.project;
    var result = {
        projectName: project.file ? project.file.name : "Untitled Project",
        path: project.file ? project.file.fsName : "",
        numItems: project.numItems,
        bitsPerChannel: project.bitsPerChannel,
        timeMode: project.timeDisplayType === TimeDisplayType.FRAMES ? "Frames" : "Timecode",
        items: []
    };

    // Count item types
    var countByType = {
        compositions: 0,
        footage: 0,
        folders: 0,
        solids: 0
    };

    // Get item information (limited for performance)
    for (var i = 1; i <= Math.min(project.numItems, 50); i++) {
        var item = project.item(i);
        var itemType = "";
        
        if (item instanceof CompItem) {
            itemType = "Composition";
            countByType.compositions++;
        } else if (item instanceof FolderItem) {
            itemType = "Folder";
            countByType.folders++;
        } else if (item instanceof FootageItem) {
            if (item.mainSource instanceof SolidSource) {
                itemType = "Solid";
                countByType.solids++;
            } else {
                itemType = "Footage";
                countByType.footage++;
            }
        }
        
        result.items.push({
            id: item.id,
            name: item.name,
            type: itemType
        });
    }
    
    result.itemCounts = countByType;

    // Include active composition metadata if available
    if (app.project.activeItem instanceof CompItem) {
        var ac = app.project.activeItem;
        result.activeComp = {
            id: ac.id,
            name: ac.name,
            width: ac.width,
            height: ac.height,
            duration: ac.duration,
            frameRate: ac.frameRate,
            numLayers: ac.numLayers
        };
    }

    return JSON.stringify(result, null, 2);
}

function listCompositions() {
    var project = app.project;
    var result = {
        compositions: []
    };
    
    // Loop through items in the project
    for (var i = 1; i <= project.numItems; i++) {
        var item = project.item(i);
        
        // Check if the item is a composition
        if (item instanceof CompItem) {
            result.compositions.push({
                id: item.id,
                name: item.name,
                duration: item.duration,
                frameRate: item.frameRate,
                width: item.width,
                height: item.height,
                numLayers: item.numLayers
            });
        }
    }
    
    return JSON.stringify(result, null, 2);
}

function getLayerInfo() {
    var project = app.project;
    var result = {
        layers: []
    };
    
    // Get the active composition
    var activeComp = null;
    if (app.project.activeItem instanceof CompItem) {
        activeComp = app.project.activeItem;
    } else {
        return JSON.stringify({ error: "No active composition" }, null, 2);
    }
    
    // Loop through layers in the active composition
    for (var i = 1; i <= activeComp.numLayers; i++) {
        var layer = activeComp.layer(i);
        var layerInfo = {
            index: layer.index,
            name: layer.name,
            enabled: layer.enabled,
            locked: layer.locked,
            threeDLayer: layer.threeDLayer,
            position: layer.property("Position").value,
            inPoint: layer.inPoint,
            outPoint: layer.outPoint
        };
        
        result.layers.push(layerInfo);
    }
    
    return JSON.stringify(result, null, 2);
}

// plus-commands.jsx
// After Effects MCP Plus: editing commands added on top of the original bridge.
// Kept in this one file so the ScriptUI panel installs as a single script. ExtendScript is ES3: no let/const, arrow functions,
// Array.indexOf/map/forEach or String.trim.

// ---------------------------------------------------------------- helpers

function plusOk(obj) { obj.status = "success"; return JSON.stringify(obj, null, 2); }
function plusErr(e) { return JSON.stringify({ status: "error", message: e.toString(), line: e.line }, null, 2); }

function plusNowStamp() {
    var d = new Date();
    function p(n) { return (n < 10 ? "0" : "") + n; }
    return d.getUTCFullYear() + "-" + p(d.getUTCMonth() + 1) + "-" + p(d.getUTCDate()) + "T" +
        p(d.getUTCHours()) + ":" + p(d.getUTCMinutes()) + ":" + p(d.getUTCSeconds()) + "Z";
}

function plusFindComp(args) {
    if (args.compId) {
        var byId = app.project.itemByID(args.compId);
        if (byId && byId instanceof CompItem) return byId;
        throw new Error("No composition with id " + args.compId);
    }
    var name = args.compName || "";
    for (var i = 1; i <= app.project.numItems; i++) {
        var it = app.project.item(i);
        if (it instanceof CompItem && it.name === name) return it;
    }
    if (!name && app.project.activeItem instanceof CompItem) return app.project.activeItem;
    throw new Error("No composition named '" + name + "'");
}

function plusFindItem(args) {
    if (args.itemId) {
        var byId = app.project.itemByID(args.itemId);
        if (byId) return byId;
        throw new Error("No project item with id " + args.itemId);
    }
    var name = args.itemName || "";
    for (var i = 1; i <= app.project.numItems; i++) {
        if (app.project.item(i).name === name) return app.project.item(i);
    }
    throw new Error("No project item named '" + name + "'");
}

function plusFindLayer(comp, args) {
    if (args.layerIndex) {
        var l = comp.layer(args.layerIndex);
        if (!l) throw new Error("No layer " + args.layerIndex + " in '" + comp.name + "'");
        return l;
    }
    if (args.layerName) {
        var byName = comp.layer(args.layerName);
        if (byName) return byName;
    }
    throw new Error("Give layerIndex or layerName (layer not found in '" + comp.name + "')");
}

function plusFolder(name) {
    if (!name) return null;
    for (var i = 1; i <= app.project.numItems; i++) {
        var it = app.project.item(i);
        if (it instanceof FolderItem && it.name === name) return it;
    }
    return app.project.items.addFolder(name);
}

function plusItemType(it) {
    if (it instanceof CompItem) return "comp";
    if (it instanceof FolderItem) return "folder";
    if (it instanceof FootageItem) {
        if (it.mainSource instanceof SolidSource) return "solid";
        if (it.mainSource && it.mainSource.isStill) return "still";
        return "footage";
    }
    return "other";
}

function plusItemInfo(it) {
    var o = { id: it.id, name: it.name, type: plusItemType(it) };
    if (it.parentFolder && it.parentFolder !== app.project.rootFolder) o.folder = it.parentFolder.name;
    if (it instanceof CompItem || it instanceof FootageItem) {
        o.width = it.width; o.height = it.height; o.pixelAspect = it.pixelAspect;
        o.duration = it.duration; o.frameRate = it.frameRate; o.hasAudio = it.hasAudio; o.hasVideo = it.hasVideo;
    }
    if (it instanceof FootageItem && it.file) o.file = it.file.fsName;
    if (it instanceof CompItem) o.numLayers = it.numLayers;
    return o;
}

function plusLayerType(l) {
    if (l instanceof TextLayer) return "text";
    if (l instanceof ShapeLayer) return "shape";
    if (l instanceof CameraLayer) return "camera";
    if (l instanceof LightLayer) return "light";
    if (l.nullLayer) return "null";
    if (l.adjustmentLayer) return "adjustment";
    if (l.source instanceof CompItem) return "comp";
    if (l.source && l.source.mainSource instanceof SolidSource) return "solid";
    if (l.source && l.source.mainSource && l.source.mainSource.isStill) return "still";
    return "footage";
}

function plusColor(c) {
    // [r,g,b] in 0-1, [r,g,b] in 0-255, or "#RRGGBB"
    if (typeof c === "string") {
        var h = c.replace("#", "");
        return [parseInt(h.substr(0, 2), 16) / 255, parseInt(h.substr(2, 2), 16) / 255, parseInt(h.substr(4, 2), 16) / 255];
    }
    if (c && c.length >= 3 && (c[0] > 1 || c[1] > 1 || c[2] > 1)) return [c[0] / 255, c[1] / 255, c[2] / 255];
    return c;
}

function plusResolveProperty(layer, path) {
    var parts = (path instanceof Array) ? path : String(path).split(">");
    var prop = layer;
    for (var i = 0; i < parts.length; i++) {
        var seg = String(parts[i]).replace(/^\s+|\s+$/g, "");
        if (!seg) continue;
        var next = null;
        try { next = prop.property(seg); } catch (e) { next = null; }
        if (!next && /^\d+$/.test(seg)) { try { next = prop.property(parseInt(seg, 10)); } catch (e2) { next = null; } }
        if (!next) {
            var have = [];
            try { for (var k = 1; k <= prop.numProperties; k++) have.push(prop.property(k).name); } catch (e3) {}
            throw new Error("Property '" + seg + "' not found under '" + (prop.name || layer.name) + "'. Children: " + have.join(", "));
        }
        prop = next;
    }
    return prop;
}

function plusDims(prop, value) {
    // Spatial properties (Position) take one ease; others take one per dimension of the stored value
    // (Scale is stored as [x,y,z] even on 2D layers).
    var t = prop.propertyValueType;
    if (t === PropertyValueType.TwoD_SPATIAL || t === PropertyValueType.ThreeD_SPATIAL) return 1;
    try { var v = prop.value; if (v instanceof Array) return v.length; } catch (e) {}
    if (value instanceof Array) return value.length;
    return 1;
}

function plusApplyEase(prop, keyIndex, ease, dims) {
    if (!ease || ease === "linear") {
        prop.setInterpolationTypeAtKey(keyIndex, KeyframeInterpolationType.LINEAR, KeyframeInterpolationType.LINEAR);
        return;
    }
    if (ease === "hold") {
        prop.setInterpolationTypeAtKey(keyIndex, KeyframeInterpolationType.HOLD, KeyframeInterpolationType.HOLD);
        return;
    }
    var influence = 75;
    var easeIn = [], easeOut = [];
    for (var d = 0; d < dims; d++) {
        easeIn.push(new KeyframeEase(0, (ease === "easeIn" || ease === "easeInOut") ? influence : 0.1));
        easeOut.push(new KeyframeEase(0, (ease === "easeOut" || ease === "easeInOut") ? influence : 0.1));
    }
    prop.setInterpolationTypeAtKey(keyIndex, KeyframeInterpolationType.BEZIER, KeyframeInterpolationType.BEZIER);
    try { prop.setTemporalEaseAtKey(keyIndex, easeIn, easeOut); }
    catch (e) { prop.setTemporalEaseAtKey(keyIndex, [easeIn[0]], [easeOut[0]]); }
}

// ---------------------------------------------------------------- project items

// importFiles {paths:[...], folderName?, sequence?, reuseExisting?=true}
function plusImportFiles(args) {
    try {
        var paths = args.paths || [];
        var folder = plusFolder(args.folderName);
        var out = [], errors = [];
        for (var i = 0; i < paths.length; i++) {
            var f = new File(paths[i]);
            if (!f.exists) { errors.push({ path: paths[i], error: "file not found" }); continue; }
            var found = null;
            if (args.reuseExisting !== false) {
                for (var j = 1; j <= app.project.numItems; j++) {
                    var it = app.project.item(j);
                    if (it instanceof FootageItem && it.file && it.file.fsName === f.fsName) { found = it; break; }
                }
            }
            try {
                if (!found) {
                    var io = new ImportOptions(f);
                    if (args.sequence && io.canImportAs(ImportAsType.FOOTAGE)) io.sequence = true;
                    found = app.project.importFile(io);
                }
                if (folder) found.parentFolder = folder;
                out.push(plusItemInfo(found));
            } catch (e) {
                errors.push({ path: paths[i], error: e.toString() });
            }
        }
        return plusOk({ imported: out, errors: errors });
    } catch (e) { return plusErr(e); }
}

// listProjectItems {type?: all|footage|still|comp|folder|solid, nameContains?}
function plusListProjectItems(args) {
    try {
        var want = args.type || "all";
        var q = (args.nameContains || "").toLowerCase();
        var out = [];
        for (var i = 1; i <= app.project.numItems; i++) {
            var it = app.project.item(i);
            var t = plusItemType(it);
            if (want !== "all" && t !== want) continue;
            if (q && it.name.toLowerCase().indexOf(q) < 0) continue;
            out.push(plusItemInfo(it));
        }
        return plusOk({ items: out, count: out.length });
    } catch (e) { return plusErr(e); }
}

// moveItemsToFolder {itemIds?:[...], itemNames?:[...], folderName}
function plusMoveItemsToFolder(args) {
    try {
        var folder = plusFolder(args.folderName);
        var moved = [], missing = [];
        for (var i = 0; i < (args.itemIds || []).length; i++) {
            var it = app.project.itemByID(args.itemIds[i]);
            if (it) { it.parentFolder = folder; moved.push(it.name); } else missing.push(args.itemIds[i]);
        }
        for (var n = 0; n < (args.itemNames || []).length; n++) {
            var found = null;
            for (var j = 1; j <= app.project.numItems; j++) {
                if (app.project.item(j).name === args.itemNames[n] && app.project.item(j) !== folder) { found = app.project.item(j); break; }
            }
            if (found) { found.parentFolder = folder; moved.push(found.name); } else missing.push(args.itemNames[n]);
        }
        return plusOk({ folder: folder.name, moved: moved, missing: missing });
    } catch (e) { return plusErr(e); }
}

// ---------------------------------------------------------------- comps and clips

// createComp {name, width, height, frameRate?, duration?, pixelAspect?, backgroundColor?, folderName?}
function plusCreateComp(args) {
    try {
        var comp = app.project.items.addComp(args.name, args.width, args.height, args.pixelAspect || 1,
            args.duration || 10, args.frameRate || 30);
        if (args.backgroundColor) comp.bgColor = plusColor(args.backgroundColor);
        var folder = plusFolder(args.folderName);
        if (folder) comp.parentFolder = folder;
        return plusOk({ comp: plusItemInfo(comp) });
    } catch (e) { return plusErr(e); }
}

// placeClip {compName|compId, itemId|itemName, startTime, sourceIn?, duration?, speed?, fit?: cover|contain|none,
//            focusX?, focusY?, scale?, position?, layerName?, audio?, opacity?}
// Adds a footage/comp item to a comp so that source time `sourceIn` appears at comp time `startTime`
// for `duration` seconds. "cover" scales to fill the comp and offsets toward focusX/focusY (0-1 of the source).
function plusPlaceClip(args) {
    try {
        var comp = plusFindComp(args);
        var item = plusFindItem(args);
        var speed = args.speed || 1;
        var sourceIn = args.sourceIn || 0;
        var start = args.startTime || 0;
        var layer = comp.layers.add(item);
        if (speed !== 1) layer.stretch = 100 / speed;
        layer.startTime = start - sourceIn / speed;
        var avail = item.duration ? (item.duration - sourceIn) / speed : (args.duration || comp.duration);
        if (item.mainSource && item.mainSource.isStill) avail = args.duration || comp.duration;
        var dur = args.duration || avail;
        var warn = null;
        if (item.duration && !(item.mainSource && item.mainSource.isStill) && dur > avail + 0.001) {
            warn = "Asked for " + dur + "s but only " + avail.toFixed(3) + "s of source remain after sourceIn; clamped.";
            dur = avail;
        }
        layer.inPoint = start;
        layer.outPoint = start + dur;
        var fit = args.fit || "cover";
        if (fit !== "none" && item.width && item.height) {
            var iw = item.width * (item.pixelAspect || 1), ih = item.height;
            var s = (fit === "contain") ? Math.min(comp.width / iw, comp.height / ih) : Math.max(comp.width / iw, comp.height / ih);
            layer.property("ADBE Transform Group").property("ADBE Scale").setValue([s * 100, s * 100]);
            var fx = (args.focusX === undefined) ? 0.5 : args.focusX;
            var fy = (args.focusY === undefined) ? 0.5 : args.focusY;
            var overX = iw * s - comp.width, overY = ih * s - comp.height;
            var px = comp.width / 2 + (overX > 0 ? (0.5 - fx) * overX : 0);
            var py = comp.height / 2 + (overY > 0 ? (0.5 - fy) * overY : 0);
            layer.property("ADBE Transform Group").property("ADBE Position").setValue([px, py]);
        }
        // explicit scale/position (comp pixels) win over fit
        if (args.scale) layer.property("ADBE Transform Group").property("ADBE Scale").setValue(args.scale);
        if (args.position) layer.property("ADBE Transform Group").property("ADBE Position").setValue(args.position);
        if (args.layerName) layer.name = args.layerName;
        if (layer.hasAudio) layer.audioEnabled = !!args.audio;
        if (args.opacity !== undefined) layer.property("ADBE Transform Group").property("ADBE Opacity").setValue(args.opacity);
        var res = { comp: comp.name, layer: { index: layer.index, name: layer.name, inPoint: layer.inPoint, outPoint: layer.outPoint, startTime: layer.startTime, stretch: layer.stretch } };
        if (warn) res.warning = warn;
        return plusOk(res);
    } catch (e) { return plusErr(e); }
}

// setLayerTiming {compName|compId, layerIndex|layerName, startTime?, inPoint?, outPoint?, stretch?}
function plusSetLayerTiming(args) {
    try {
        var comp = plusFindComp(args);
        var layer = plusFindLayer(comp, args);
        if (args.stretch !== undefined) layer.stretch = args.stretch;
        if (args.startTime !== undefined) layer.startTime = args.startTime;
        if (args.inPoint !== undefined) layer.inPoint = args.inPoint;
        if (args.outPoint !== undefined) layer.outPoint = args.outPoint;
        return plusOk({ layer: { index: layer.index, name: layer.name, startTime: layer.startTime, inPoint: layer.inPoint, outPoint: layer.outPoint, stretch: layer.stretch } });
    } catch (e) { return plusErr(e); }
}

// reorderLayer {compName|compId, layerIndex|layerName, toIndex? | below?: layerName | above?: layerName}
function plusReorderLayer(args) {
    try {
        var comp = plusFindComp(args);
        var layer = plusFindLayer(comp, args);
        if (args.below) { layer.moveAfter(plusFindLayer(comp, { layerName: args.below })); }
        else if (args.above) { layer.moveBefore(plusFindLayer(comp, { layerName: args.above })); }
        else if (args.toIndex) {
            if (args.toIndex <= 1) layer.moveToBeginning();
            else if (args.toIndex >= comp.numLayers) layer.moveToEnd();
            else { var ref = comp.layer(args.toIndex); if (ref !== layer) { if (ref.index > layer.index) layer.moveAfter(ref); else layer.moveBefore(ref); } }
        } else throw new Error("Give toIndex, below or above");
        return plusOk({ layer: { name: layer.name, index: layer.index } });
    } catch (e) { return plusErr(e); }
}

// precomposeLayers {compName|compId, layerIndices:[...], newCompName, moveAllAttributes?=true}
function plusPrecomposeLayers(args) {
    try {
        var comp = plusFindComp(args);
        var idx = args.layerIndices || [];
        if (!idx.length) throw new Error("layerIndices is empty");
        var nc = comp.layers.precompose(idx, args.newCompName || (comp.name + " precomp"), args.moveAllAttributes !== false);
        return plusOk({ newComp: plusItemInfo(nc) });
    } catch (e) { return plusErr(e); }
}

// getCompInfo {compName|compId}
function plusGetCompInfo(args) {
    try {
        var comp = plusFindComp(args);
        var layers = [];
        for (var i = 1; i <= comp.numLayers; i++) {
            var l = comp.layer(i);
            var o = { index: i, name: l.name, type: plusLayerType(l), enabled: l.enabled, startTime: l.startTime,
                inPoint: l.inPoint, outPoint: l.outPoint, stretch: l.stretch };
            if (l.source) o.source = l.source.name;
            if (l.hasAudio) o.audioEnabled = l.audioEnabled;
            try {
                var fx = l.property("ADBE Effect Parade");
                if (fx && fx.numProperties) { o.effects = []; for (var k = 1; k <= fx.numProperties; k++) o.effects.push(fx.property(k).name); }
            } catch (e) {}
            if (l instanceof TextLayer) { try { o.text = l.property("ADBE Text Properties").property("ADBE Text Document").value.text; } catch (e2) {} }
            layers.push(o);
        }
        var info = plusItemInfo(comp);
        info.layers = layers;
        info.workAreaStart = comp.workAreaStart; info.workAreaDuration = comp.workAreaDuration;
        return plusOk({ comp: info });
    } catch (e) { return plusErr(e); }
}

// ---------------------------------------------------------------- properties, effects, text

// setPropertyValue {compName|compId, layerIndex|layerName, propertyPath, value?, keyframes?:[{time,value,ease?}],
//                   expression?, clearKeyframes?}
// propertyPath: "Transform>Opacity", "Effects>Linear Wipe>Transition Completion", or match names, ">"-separated or an array.
function plusSetPropertyValue(args) {
    try {
        var comp = plusFindComp(args);
        var layer = plusFindLayer(comp, args);
        var prop = plusResolveProperty(layer, args.propertyPath);
        var isColor = prop.propertyValueType === PropertyValueType.COLOR;
        if (args.clearKeyframes) { while (prop.numKeys > 0) prop.removeKey(1); }
        if (args.keyframes && args.keyframes.length) {
            for (var i = 0; i < args.keyframes.length; i++) {
                var k = args.keyframes[i];
                var v = isColor ? plusColor(k.value) : k.value;
                prop.setValueAtTime(k.time, v);
            }
            for (var j = 0; j < args.keyframes.length; j++) {
                var kk = args.keyframes[j];
                var ki = prop.nearestKeyIndex(kk.time);
                plusApplyEase(prop, ki, kk.ease || args.ease, plusDims(prop, kk.value));
            }
        } else if (args.value !== undefined) {
            var val = isColor ? plusColor(args.value) : args.value;
            if (prop.numKeys > 0) prop.setValueAtTime(comp.time, val); else prop.setValue(val);
        }
        if (args.expression !== undefined) prop.expression = args.expression;
        return plusOk({ layer: layer.name, property: prop.name, matchName: prop.matchName, numKeys: prop.numKeys });
    } catch (e) { return plusErr(e); }
}

// addEffect {compName|compId, layerIndex|layerName, matchName?|effectName?, settings?: {displayName: value}}
function plusAddEffect(args) {
    try {
        var comp = plusFindComp(args);
        var layer = plusFindLayer(comp, args);
        var fxGroup = layer.property("ADBE Effect Parade");
        var eff = fxGroup.addProperty(args.matchName || args.effectName);
        var props = [];
        for (var i = 1; i <= eff.numProperties; i++) { try { props.push(eff.property(i).name); } catch (e) {} }
        var settings = args.settings || {};
        var errors = [];
        for (var key in settings) {
            if (!settings.hasOwnProperty(key)) continue;
            try {
                var p = eff.property(key);
                var v = settings[key];
                if (p.propertyValueType === PropertyValueType.COLOR) v = plusColor(v);
                p.setValue(v);
            } catch (e2) { errors.push(key + ": " + e2.toString()); }
        }
        return plusOk({ layer: layer.name, effect: eff.name, matchName: eff.matchName, effectIndex: eff.propertyIndex, properties: props, errors: errors });
    } catch (e) { return plusErr(e); }
}

// createStyledText {compName|compId, runs:[{text, font?, size?, color?, tracking?, fauxBold?, fauxItalic?}],
//                   position:[x,y], box?:[w,h], justification?: left|center|right, leading?, startTime?, duration?,
//                   layerName?, anchor?: "top-left"|"baseline"}
// One text layer; each run can use its own font/size/colour (needs AE 24.3+ per-character styling,
// otherwise the whole layer takes the first run's style and a warning is returned).
function plusCreateStyledText(args) {
    try {
        var comp = plusFindComp(args);
        var runs = args.runs || [{ text: args.text || "" }];
        var full = "";
        // AE breaks lines on \r; one character for one keeps the run offsets right
        for (var i = 0; i < runs.length; i++) { runs[i].text = String(runs[i].text).replace(/\r\n|\n/g, "\r"); full += runs[i].text; }
        var layer = args.box ? comp.layers.addBoxText(args.box, full) : comp.layers.addText(full);
        var tp = layer.property("ADBE Text Properties").property("ADBE Text Document");
        var td = tp.value;
        var r0 = runs[0];
        try { td.resetCharStyle(); } catch (eReset) {}
        if (r0.font) td.font = r0.font;
        if (r0.size) td.fontSize = r0.size;
        td.applyFill = true;
        td.fillColor = plusColor(r0.color || [1, 1, 1]);
        if (r0.tracking !== undefined) td.tracking = r0.tracking;
        if (args.leading) { td.autoLeading = false; td.leading = args.leading; }
        var j = args.justification || "left";
        td.justification = j === "center" ? ParagraphJustification.CENTER_JUSTIFY : (j === "right" ? ParagraphJustification.RIGHT_JUSTIFY : ParagraphJustification.LEFT_JUSTIFY);
        tp.setValue(td);
        var warning = null;
        if (runs.length > 1) {
            td = tp.value;
            if (typeof td.characterRange === "function") {
                var pos = 0;
                for (var r = 0; r < runs.length; r++) {
                    var run = runs[r], len = run.text.length;
                    if (len > 0) {
                        var cr = td.characterRange(pos, pos + len);
                        if (run.font) cr.font = run.font;
                        if (run.size) cr.fontSize = run.size;
                        if (run.color) cr.fillColor = plusColor(run.color);
                        if (run.tracking !== undefined) cr.tracking = run.tracking;
                        if (run.fauxBold !== undefined) cr.fauxBold = run.fauxBold;
                        if (run.fauxItalic !== undefined) cr.fauxItalic = run.fauxItalic;
                    }
                    pos += len;
                }
                tp.setValue(td);
            } else {
                warning = "This After Effects version has no per-character text styling (needs 24.3+); the whole layer uses the first run's style.";
            }
        }
        if (args.position) layer.property("ADBE Transform Group").property("ADBE Position").setValue(args.position);
        // anchor: which point of the text's box sits at `position` (default: the first line's baseline)
        var anchors = { "top-left": [0, 0], "top-center": [0.5, 0], "top-right": [1, 0], "center-left": [0, 0.5],
            "center": [0.5, 0.5], "center-right": [1, 0.5], "bottom-left": [0, 1], "bottom-center": [0.5, 1], "bottom-right": [1, 1] };
        if (args.anchor && anchors[args.anchor]) {
            var rect0 = layer.sourceRectAtTime(args.startTime || 0, false);
            var an = anchors[args.anchor];
            layer.property("ADBE Transform Group").property("ADBE Anchor Point").setValue([rect0.left + rect0.width * an[0], rect0.top + rect0.height * an[1]]);
        }
        var st = args.startTime || 0;
        layer.startTime = 0;
        layer.inPoint = st;
        layer.outPoint = st + (args.duration || (comp.duration - st));
        if (args.layerName) layer.name = args.layerName;
        var rect = layer.sourceRectAtTime(st, false);
        var p = layer.property("ADBE Transform Group").property("ADBE Position").value;
        var a = layer.property("ADBE Transform Group").property("ADBE Anchor Point").value;
        var res = { layer: { index: layer.index, name: layer.name, inPoint: layer.inPoint, outPoint: layer.outPoint },
            bounds: { left: p[0] - a[0] + rect.left, top: p[1] - a[1] + rect.top, width: rect.width, height: rect.height } };
        if (warning) res.warning = warning;
        return plusOk(res);
    } catch (e) { return plusErr(e); }
}

// findFonts {query} -> installed fonts matching the query (AE 24+), with the PostScript names text needs
function plusFindFonts(args) {
    try {
        var q = (args.query || "").toLowerCase();
        if (!app.fonts || !app.fonts.allFonts) throw new Error("Font listing needs After Effects 24.0 or later");
        var out = [], groups = app.fonts.allFonts;
        for (var g = 0; g < groups.length; g++) {
            for (var f = 0; f < groups[g].length; f++) {
                var font = groups[g][f];
                var hay = (font.familyName + " " + font.styleName + " " + font.postScriptName).toLowerCase();
                if (!q || hay.indexOf(q) >= 0) out.push({ family: font.familyName, style: font.styleName, postScriptName: font.postScriptName });
                if (out.length >= 200) break;
            }
        }
        return plusOk({ fonts: out, count: out.length });
    } catch (e) { return plusErr(e); }
}

// ---------------------------------------------------------------- output

// saveFrame {compName|compId, time, path} -> PNG of one frame (for review)
function plusSaveFrame(args) {
    try {
        var comp = plusFindComp(args);
        var f = new File(args.path);
        if (!f.parent.exists) f.parent.create();
        comp.saveFrameToPng(args.time || 0, f);
        return plusOk({ comp: comp.name, time: args.time || 0, path: f.fsName });
    } catch (e) { return plusErr(e); }
}

// addToRenderQueue {compName|compId, outputPath, outputModuleTemplate?, renderSettingsTemplate?}
// Queues only: the render itself is left to the user.
function plusAddToRenderQueue(args) {
    try {
        var comp = plusFindComp(args);
        var removed = 0;
        if (args.replace) {
            // drop earlier queued items for this comp so a rebuild doesn't leave duplicates
            for (var q = app.project.renderQueue.numItems; q >= 1; q--) {
                var it = app.project.renderQueue.item(q);
                if (it.comp === comp && (it.status === RQItemStatus.QUEUED || it.status === RQItemStatus.UNQUEUED || it.status === RQItemStatus.NEEDS_OUTPUT)) { it.remove(); removed++; }
            }
        }
        var rq = app.project.renderQueue.items.add(comp);
        var warnings = [];
        if (args.renderSettingsTemplate) { try { rq.applyTemplate(args.renderSettingsTemplate); } catch (e) { warnings.push("render settings template: " + e.toString()); } }
        var om = rq.outputModule(1);
        if (args.outputModuleTemplate) {
            try { om.applyTemplate(args.outputModuleTemplate); }
            catch (e2) { warnings.push("output module template '" + args.outputModuleTemplate + "' not applied; available: " + om.templates.join(", ")); }
        }
        if (args.outputPath) {
            var f = new File(args.outputPath);
            if (!f.parent.exists) f.parent.create();
            om.file = f;
        }
        return plusOk({ comp: comp.name, renderQueueIndex: app.project.renderQueue.numItems, replaced: removed, output: om.file ? om.file.fsName : null, warnings: warnings, availableTemplates: om.templates });
    } catch (e) { return plusErr(e); }
}

// saveProject {path?}
function plusSaveProject(args) {
    try {
        if (args.path) {
            var f = new File(args.path);
            if (!f.parent.exists) f.parent.create();
            app.project.save(f);
        } else {
            if (!app.project.file) throw new Error("Project has never been saved; give a path");
            app.project.save();
        }
        return plusOk({ path: app.project.file ? app.project.file.fsName : null });
    } catch (e) { return plusErr(e); }
}

// ---------------------------------------------------------------- batch

// batch {steps:[{command, args}], stopOnError?=true, undoName?}
// Runs several commands in one round trip and one undo group.
function plusBatch(args) {
    var results = [];
    var stop = args.stopOnError !== false;
    app.beginUndoGroup(args.undoName || "MCP batch");
    try {
        var steps = args.steps || [];
        for (var i = 0; i < steps.length; i++) {
            var s = steps[i];
            if (s.command === "batch") { results.push({ step: i, command: "batch", status: "error", message: "nested batch not allowed" }); if (stop) break; continue; }
            var raw = dispatchCommand(s.command, s.args || {});
            var parsed;
            try { parsed = JSON.parse(raw); } catch (e) { parsed = { raw: raw }; }
            parsed.step = i; parsed.command = s.command;
            results.push(parsed);
            var failed = parsed.status === "error" || parsed.success === false || parsed.error;
            if (failed && stop) break;
        }
    } finally {
        app.endUndoGroup();
    }
    var nErr = 0;
    for (var k = 0; k < results.length; k++) if (results[k].status === "error" || results[k].success === false || results[k].error) nErr++;
    return JSON.stringify({ status: nErr ? "partial" : "success", steps: results.length, errors: nErr, results: results }, null, 2);
}


// Runs one command and returns its JSON string (used by executeCommand and by batch)
function dispatchCommand(command, args) {
    var result = "";
    switch (command) {
        case "getProjectInfo":
            result = getProjectInfo();
            break;
        case "listCompositions":
            result = listCompositions();
            break;
        case "getLayerInfo":
            result = getLayerInfo();
            break;
        case "createComposition":
            logToPanel("Calling createComposition function...");
            result = createComposition(args);
            logToPanel("Returned from createComposition.");
            break;
        case "createTextLayer":
            logToPanel("Calling createTextLayer function...");
            result = createTextLayer(args);
            logToPanel("Returned from createTextLayer.");
            break;
        case "createShapeLayer":
            logToPanel("Calling createShapeLayer function...");
            result = createShapeLayer(args);
            logToPanel("Returned from createShapeLayer. Result type: " + typeof result);
            break;
        case "createSolidLayer":
            logToPanel("Calling createSolidLayer function...");
            result = createSolidLayer(args);
            logToPanel("Returned from createSolidLayer.");
            break;
        case "setLayerProperties":
            logToPanel("Calling setLayerProperties function...");
            result = setLayerProperties(args);
            logToPanel("Returned from setLayerProperties.");
            break;
        case "setLayerKeyframe":
            logToPanel("Calling setLayerKeyframe function...");
            result = setLayerKeyframe(args.compIndex, args.layerIndex, args.propertyName, args.timeInSeconds, args.value);
            logToPanel("Returned from setLayerKeyframe.");
            break;
        case "setLayerExpression":
            logToPanel("Calling setLayerExpression function...");
            result = setLayerExpression(args.compIndex, args.layerIndex, args.propertyName, args.expressionString);
            logToPanel("Returned from setLayerExpression.");
            break;
        case "applyEffect":
            logToPanel("Calling applyEffect function...");
            result = applyEffect(args);
            logToPanel("Returned from applyEffect.");
            break;
        case "applyEffectTemplate":
            logToPanel("Calling applyEffectTemplate function...");
            result = applyEffectTemplate(args);
            logToPanel("Returned from applyEffectTemplate.");
            break;
        case "bridgeTestEffects":
            logToPanel("Calling bridgeTestEffects function...");
            result = bridgeTestEffects(args);
            logToPanel("Returned from bridgeTestEffects.");
            break;
        case "createCamera":
            logToPanel("Calling createCamera function...");
            result = createCamera(args);
            logToPanel("Returned from createCamera.");
            break;
        case "batchSetLayerProperties":
            logToPanel("Calling batchSetLayerProperties function...");
            result = batchSetLayerProperties(args);
            logToPanel("Returned from batchSetLayerProperties.");
            break;
        case "setCompositionProperties":
            logToPanel("Calling setCompositionProperties function...");
            result = setCompositionProperties(args);
            logToPanel("Returned from setCompositionProperties.");
            break;
        case "duplicateLayer":
            logToPanel("Calling duplicateLayer function...");
            result = duplicateLayer(args);
            logToPanel("Returned from duplicateLayer.");
            break;
        case "deleteLayer":
            logToPanel("Calling deleteLayer function...");
            result = deleteLayer(args);
            logToPanel("Returned from deleteLayer.");
            break;
        case "setLayerMask":
            logToPanel("Calling setLayerMask function...");
            result = setLayerMask(args);
            logToPanel("Returned from setLayerMask.");
            break;
        // --- After Effects MCP Plus commands ---
        case "importFiles":
            result = plusImportFiles(args);
            break;
        case "listProjectItems":
            result = plusListProjectItems(args);
            break;
        case "moveItemsToFolder":
            result = plusMoveItemsToFolder(args);
            break;
        case "createComp":
            result = plusCreateComp(args);
            break;
        case "placeClip":
            result = plusPlaceClip(args);
            break;
        case "setLayerTiming":
            result = plusSetLayerTiming(args);
            break;
        case "reorderLayer":
            result = plusReorderLayer(args);
            break;
        case "precomposeLayers":
            result = plusPrecomposeLayers(args);
            break;
        case "getCompInfo":
            result = plusGetCompInfo(args);
            break;
        case "setPropertyValue":
            result = plusSetPropertyValue(args);
            break;
        case "addEffect":
            result = plusAddEffect(args);
            break;
        case "createStyledText":
            result = plusCreateStyledText(args);
            break;
        case "findFonts":
            result = plusFindFonts(args);
            break;
        case "saveFrame":
            result = plusSaveFrame(args);
            break;
        case "addToRenderQueue":
            result = plusAddToRenderQueue(args);
            break;
        case "saveProject":
            result = plusSaveProject(args);
            break;
        case "batch":
            result = plusBatch(args);
            break;
        default:
            result = JSON.stringify({ error: "Unknown command: " + command });
    }
    return result;
}

// Execute command
function executeCommand(command, args) {
    var result = "";

    logToPanel("Executing command: " + command);
    statusText.text = "Running: " + command;
    panel.update();

    try {
        logToPanel("Attempting to execute: " + command); // Log before switch
        // Use a switch statement for clarity
        result = dispatchCommand(command, args);
        logToPanel("Execution finished for: " + command); // Log after switch
        
        // Save the result (ensure result is always a string)
        logToPanel("Preparing to write result file...");
        var resultString = (typeof result === 'string') ? result : JSON.stringify(result);
        
        // Try to parse the result as JSON to add a timestamp
        try {
            var resultObj = JSON.parse(resultString);
            // ids first, so nothing below can stop the server from matching this answer
            resultObj._commandExecuted = command;
            if (currentRequestId) resultObj._requestId = currentRequestId;
            // (ExtendScript is ES3: no Date.toISOString, so plusNowStamp builds the timestamp)
            resultObj._responseTimestamp = plusNowStamp();
            resultString = JSON.stringify(resultObj, null, 2);
            logToPanel("Added timestamp to result JSON for tracking freshness.");
        } catch (parseError) {
            // If it's not valid JSON, append the timestamp as a comment
            logToPanel("Could not parse result as JSON to add timestamp: " + parseError.toString());
            // We'll still continue with the original string
        }
        
        var resultFile = new File(getResultFilePath());
        resultFile.encoding = "UTF-8"; // Ensure UTF-8 encoding
        logToPanel("Opening result file for writing...");
        var opened = resultFile.open("w");
        if (!opened) {
            logToPanel("ERROR: Failed to open result file for writing: " + resultFile.fsName);
            throw new Error("Failed to open result file for writing.");
        }
        logToPanel("Writing to result file...");
        var written = resultFile.write(resultString);
        if (!written) {
             logToPanel("ERROR: Failed to write to result file (write returned false): " + resultFile.fsName);
             // Still try to close, but log the error
        }
        logToPanel("Closing result file...");
        var closed = resultFile.close();
         if (!closed) {
             logToPanel("ERROR: Failed to close result file: " + resultFile.fsName);
             // Continue, but log the error
        }
        logToPanel("Result file write process complete.");
        
        logToPanel("Command completed successfully: " + command); // Changed log message
        statusText.text = "Command completed: " + command;
        
        // Update command file status
        logToPanel("Updating command status to completed...");
        updateCommandStatus("completed");
        logToPanel("Command status updated.");
        
    } catch (error) {
        var errorMsg = "ERROR in executeCommand for '" + command + "': " + error.toString() + (error.line ? " (line: " + error.line + ")" : "");
        logToPanel(errorMsg); // Log detailed error
        statusText.text = "Error: " + error.toString();
        
        // Write detailed error to result file
        try {
            logToPanel("Attempting to write ERROR to result file...");
            var errorResult = JSON.stringify({ 
                status: "error", 
                command: command,
                message: error.toString(),
                line: error.line,
                fileName: error.fileName
            });
            var errorFile = new File(getResultFilePath());
            errorFile.encoding = "UTF-8";
            if (errorFile.open("w")) {
                errorFile.write(errorResult);
                errorFile.close();
                logToPanel("Successfully wrote ERROR to result file.");
            } else {
                 logToPanel("CRITICAL ERROR: Failed to open result file to write error!");
            }
        } catch (writeError) {
             logToPanel("CRITICAL ERROR: Failed to write error to result file: " + writeError.toString());
        }
        
        // Update command file status even after error
        logToPanel("Updating command status to error...");
        updateCommandStatus("error");
        logToPanel("Command status updated to error.");
    }
}

// Update command file status
function updateCommandStatus(status) {
    try {
        var commandFile = new File(getCommandFilePath());
        if (commandFile.exists) {
            commandFile.encoding = "UTF-8";
            commandFile.open("r");
            var content = commandFile.read();
            commandFile.close();
            
            if (content) {
                var commandData = JSON.parse(content);
                commandData.status = status;
                
                commandFile.encoding = "UTF-8";
                commandFile.open("w");
                commandFile.write(JSON.stringify(commandData, null, 2));
                commandFile.close();
            }
        }
    } catch (e) {
        logToPanel("Error updating command status: " + e.toString());
    }
}

// Log message to panel
function logToPanel(message) {
    var timestamp = new Date().toLocaleTimeString();
    logText.text = timestamp + ": " + message + "\n" + logText.text;
}

// Check for new commands
function checkForCommands() {
    if (!autoRunCheckbox.value || isChecking) return;
    
    isChecking = true;
    
    try {
        var commandFile = new File(getCommandFilePath());
        if (commandFile.exists) {
            commandFile.encoding = "UTF-8";
            commandFile.open("r");
            var content = commandFile.read();
            commandFile.close();
            
            if (content) {
                var commandData = (typeof JSON !== "undefined" && JSON.parse)
                    ? JSON.parse(content)
                    : eval("(" + content + ")");
                
                // Only execute pending commands
                if (commandData.status === "pending") {
                    // Update status to running
                    updateCommandStatus("running");
                    
                    // Execute the command
                    currentRequestId = commandData.requestId || null;
                    executeCommand(commandData.command, commandData.args || {});
                }
            }
        }
    } catch (e) {
        logToPanel("Error checking for commands: " + e.toString());
    }
    
    isChecking = false;
}

// Set up timer to check for commands
function startCommandChecker() {
    app.scheduleTask("checkForCommands()", checkInterval, true);
}

// Add manual check button
var checkButton = panel.add("button", undefined, "Check for Commands Now");
checkButton.onClick = function() {
    logToPanel("Manually checking for commands");
    checkForCommands();
};

// Log startup
logToPanel("MCP Bridge Auto started");
logToPanel("Command file: " + getCommandFilePath());
statusText.text = "Ready - Auto-run is " + (autoRunCheckbox.value ? "ON" : "OFF");

// Start the command checker
startCommandChecker();

// Show the panel
panel.center();
panel.show();

