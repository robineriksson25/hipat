import logging
import xml.etree.ElementTree as ET

_logger = logging.getLogger(__name__)

DEFAULT_SKIPS = {
        "skipPPinsRun": "no", "skipXpfNavDiffRun": "no", 
        "skipGenDiRun": "no", "skipXpf2pyRun": "no", "skipParamGen": "no", "skipUdtExporterRun": "no"
}

def load_config(file_path):
    """Parses the XML file and returns the tree object."""
    return ET.parse(file_path)

def save_config(tree, file_path):
    """Write the XML tree to disk with indentation."""
    if hasattr(ET, "indent"):
        ET.indent(tree, space="    ")
        
    tree.write(file_path, encoding="iso-8859-1", xml_declaration=True)

def write_xml(path: str, content):
    """Write raw XML bytes or string to a file."""
    with open(path, "wb") as f:
        if isinstance(content, bytes):
            f.write(content)
        else:
            f.write(content.encode("utf-8"))

def add_batch(tree, batch_name, enabled="yes", skip_params=None):
    """Add a new batch element to the params.xml tree."""

    root = tree.getroot()
    batches_el = root.find("batches")
    if batches_el is None:
        batches_el = ET.SubElement(root, "batches")
    
    if batches_el.find(f"./batch[@name='{batch_name}']") is not None:
        _logger.warning(f"Batch '{batch_name}' already exists.")
        return

    attribs = {"name": batch_name, "enabled": enabled}
    

    if skip_params:
        DEFAULT_SKIPS.update(skip_params)
    attribs.update(DEFAULT_SKIPS)
    
    # Create the batch element and its structural <scenarios> child
    new_batch = ET.SubElement(batches_el, "batch", attribs)
    ET.SubElement(new_batch, "scenarios")
    _logger.debug(f"Successfully added batch: {batch_name}")

def remove_batch(tree, batch_name):
    """Remove a batch element by name from the params.xml tree."""
    root = tree.getroot()
    batches_el = root.find("batches")

    if batches_el is None:
        _logger.warning("No batches element found.")
        return

    batch_el = batches_el.find(f"./batch[@name='{batch_name}']")

    if batch_el is None:
        _logger.warning(f"Batch '{batch_name}' does not exist.")
        return

    batches_el.remove(batch_el)
    _logger.debug(f"Successfully removed batch: {batch_name}")

# 2) Change scenarios in a given batch to match an inputted list
def set_batch_scenarios(tree, batch_name, scenario_list):
    """
    Finds a batch by name, purges its old scenarios, and 
    populates it with the list of scenario file names provided.
    """
    root = tree.getroot()
    batch_el = root.find(f".//batch[@name='{batch_name}']")
    
    if batch_el is None:
        _logger.error(f"Batch '{batch_name}' not found.")
        return
        
    scenarios_el = batch_el.find("scenarios")
    if scenarios_el is None:
        scenarios_el = ET.SubElement(batch_el, "scenarios")
    else:
        # Clear out existing <scen> tags safely
        for old_scen in list(scenarios_el.findall("scen")):
            scenarios_el.remove(old_scen)
            
    # Inject new scenarios
    for file_name in scenario_list:
        ET.SubElement(scenarios_el, "scen", file_name=file_name)
    _logger.debug(f"Updated scenarios for batch '{batch_name}'. Total: {len(scenario_list)}")


# 3) Enable only the batch that is specified
def enable_only_batch(tree, target_batch_name):
    """
    Iterates through all batches, switching the target batch to enabled='yes' 
    while disabling ('no') all other batches.
    """
    root = tree.getroot()
    all_batches = root.findall(".//batch")
    
    found = False
    for batch in all_batches:
        if batch.get("name") == target_batch_name:
            batch.set("enabled", "yes")
            found = True
        else:
            batch.set("enabled", "no")
            
    if not found:
        _logger.warning(f"Target batch '{target_batch_name}' was not found in the file to enable.")
    else:
        _logger.info(f"Isolated active execution state exclusively to: '{target_batch_name}'")


# 4) Configure the skip* params for any batch
def configure_batch_skips(tree, batch_name, skip_params, skip_all = False):
    """
    Modifies specific step-skipping attributes on an existing batch element.
    skip_params: dict, e.g., {"skipPPinsRun": "yes"}
    """
    bool_map = {True: "yes", False: "no"}
    skips = {k: bool_map[v] for k, v in skip_params.items() if k in DEFAULT_SKIPS}

    root = tree.getroot()
    batch_el = root.find(f".//batch[@name='{batch_name}']")
    
    if batch_el is None:
        _logger.error(f"Batch '{batch_name}' not found.")
        return
    if skip_all:
        for param_name, default_val in DEFAULT_SKIPS.items():
            batch_el.set(param_name, "yes")
    else:
        for param_name, default_val in DEFAULT_SKIPS.items():
            if (state_value := skips.get(param_name)) is not None and state_value != default_val:
                batch_el.set(param_name, state_value)
            else:
                batch_el.set(param_name, default_val)
    
    _logger.debug(f"Updated skip parameter directives for batch '{batch_name}'")

