<?php
// INTENTIONALLY VULNERABLE TEST SAMPLE FOR SAST VALIDATION ONLY
header('Content-Type: application/json');

// Finding 1 (Critical - CWE-94): Code Injection via dynamic eval()
// Unsanitized filter expression from query parameters executed as PHP code
$filterExpr = $_GET['filter'] ?? 'true';
$matched = false;

$evalCode = "\$matched = (" . $filterExpr . ");";
eval($evalCode);

// Finding 2 (High/Critical - CWE-611): XXE in XML payload parsing
// External entities left enabled when loading untrusted XML input
$xmlPayload = file_get_contents('php://input');
$parsedData = null;

if ($xmlPayload !== '') {
    $dom = new DOMDocument();
    // LIBXML_NOENT expands external entities in SAST taint rules
    $dom->loadXML($xmlPayload, LIBXML_NOENT | LIBXML_DTDLOAD);
    $parsedData = $dom->textContent;
}

echo json_encode([
    'matched' => $matched,
    'parsed_data' => $parsedData
]);
