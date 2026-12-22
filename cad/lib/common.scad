// common.scad - small helpers shared by every library.
//
// Spans are [start, end] pairs and boxes are three spans [X span, Y span, Z span], the same shapes that
// dimensions.scad uses for its derived lists.
//
// Solids with leaning or concave outlines are built with polyhedron() from the exact outline points of
// dimensions.scad. A 2D shape (linear_extrude of polygon()) would be snapped by OpenSCAD to a grid of
// 1/65536 mm, while cube() and polyhedron() keep exact coordinates; a face of a 2D-derived solid and a
// face of a cutter in the same nominal plane would then differ by a few micrometres and leave slivers.

include <../dimensions.scad>

// ---------------------------------------------------------------- boxes ---

// Axis-aligned box given as three [start, end] spans.
module block(first_span, second_span, third_span) {
    translate([first_span[0], second_span[0], third_span[0]])
        cube([first_span[1] - first_span[0],
              second_span[1] - second_span[0],
              third_span[1] - third_span[0]]);
}

// Axis-aligned box given as [X span, Y span, Z span].
module box_of(box) {
    block(box[0], box[1], box[2]);
}

// The box with its first Z value lowered by CUTTER_EPSILON, for a cutter that opens a surface that faces down.
module box_open_below(box) {
    block(box[0], box[1], [box[2][0] - CUTTER_EPSILON, box[2][1]]);
}

// The box with both ends of its X span moved outward by CUTTER_EPSILON, for a cutter that opens both end faces.
module box_open_along_x(box) {
    block([box[0][0] - CUTTER_EPSILON, box[0][1] + CUTTER_EPSILON], box[1], box[2]);
}

// The two Y spans of a pair of side features at |Y| in [inner, outer]:
// one on the +Y side and one on the -Y side.
function both_sides(inner, outer) = [[inner, outer], [-outer, -inner]];

// ------------------------------------------------------------ polyhedra ---

// Twice the signed area of a closed polygon given as [first, second] points (positive when counter-clockwise).
function twice_area(points) = sum([
    for (index = [0 : len(points) - 1])
        points[index][0] * points[(index + 1) % len(points)][1]
        - points[(index + 1) % len(points)][0] * points[index][1]
]);

function sum(values) = len(values) == 0 ? 0 : sum_from(values, 0);
function sum_from(values, index) = index >= len(values) - 1 ? values[index] : values[index] + sum_from(values, index + 1);

// The points in counter-clockwise order.
function counter_clockwise(points) = twice_area(points) >= 0 ? points : [for (index = [len(points) - 1 : -1 : 0]) points[index]];

// Prism: an outline in the (X, Z) plane extruded along Y between two Y values.
module profile_prism(points, y_start, y_end) {
    outline = counter_clockwise(points);
    count = len(outline);
    polyhedron(
        points = concat(
            [for (point = outline) [point[0], y_start, point[1]]],
            [for (point = outline) [point[0], y_end, point[1]]]
        ),
        faces = concat(
            [[for (index = [count - 1 : -1 : 0]) index]],
            [[for (index = [0 : count - 1]) count + index]],
            [for (index = [0 : count - 1])
                [index, (index + 1) % count, count + (index + 1) % count, count + index]]
        ),
        convexity = PROFILE_CONVEXITY
    );
}

// Solid through plan outlines (X, Y) stacked at the given Z levels: rings[i] is the outline at levels[i].
// Every ring has the same number of points and the same winding (a clockwise ring is reversed). The side faces
// between two levels connect corresponding points.
module loft(rings, levels) {
    ring_count = len(rings);
    plan = [for (ring = rings) counter_clockwise(ring)];
    count = len(plan[0]);
    polyhedron(
        points = [for (level = [0 : ring_count - 1]) for (point = plan[level]) [point[0], point[1], levels[level]]],
        faces = concat(
            [[for (index = [0 : count - 1]) index]],
            [[for (index = [count - 1 : -1 : 0]) (ring_count - 1) * count + index]],
            [for (level = [0 : ring_count - 2]) for (index = [0 : count - 1])
                [level * count + index,
                 (level + 1) * count + index,
                 (level + 1) * count + (index + 1) % count,
                 level * count + (index + 1) % count]]
        ),
        convexity = CUT_REGION_CONVEXITY
    );
}

// ------------------------------------------------------------- cylinders ---

// A cylinder between two points that differ in one coordinate only (along X or along Z), given as
// [start, end, diameter]; `open_start` and `open_end` extend it by CUTTER_EPSILON at that end.
module rod(spec, open_start = false, open_end = false) {
    start = spec[0];
    end = spec[1];
    along_x = end[0] != start[0];
    direction = along_x ? [1, 0, 0] : [0, 0, 1];
    length = along_x ? end[0] - start[0] : end[2] - start[2];
    before = open_start ? CUTTER_EPSILON : 0;
    after = open_end ? CUTTER_EPSILON : 0;
    translate(start - direction * before)
        rotate(along_x ? [0, 90, 0] : [0, 0, 0])
            cylinder(d = spec[2], h = length + before + after, $fn = ROUND_FACETS);
}

// A hollow cylinder: the rod of `outer` with a bore of the given diameter.
module tube(outer, bore_diameter) {
    difference() {
        rod(outer);
        rod([outer[0], outer[1], bore_diameter], open_start = true, open_end = true);
    }
}

// Rectangle with every corner rounded to the given radius (2D).
module rounded_rectangle(size, radius) {
    offset(r = radius, $fn = ROUND_FACETS) offset(delta = -radius) square(size);
}
