from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGroupBox, QLabel, QComboBox,
    QPushButton, QGraphicsView, QGraphicsScene, QGraphicsItem, QGraphicsRectItem,
    QGraphicsTextItem, QGraphicsLineItem, QInputDialog, QMessageBox, QLineEdit
    
)
from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import QPen, QBrush, QColor, QFont, QPainter
from typing import TYPE_CHECKING
import uuid

if TYPE_CHECKING:
    from controllers.main_controller import Controller

class ScenarioTreeEditor(QWidget):
    """Visual editor for branching scenario trees with option toggling."""
    def __init__(self, main_controller: 'Controller'):
        super().__init__()
        self.main_controller = main_controller
        self.controller = self.main_controller.scenarioTreeController
        self.create_ui()
        self.scene.selectionChanged.connect(self.on_selection_changed)
    
    def create_ui(self):
        main_layout = QHBoxLayout(self)

        # LEFT PANEL
        left_panel = QVBoxLayout()
        
        control_group = QGroupBox("Tree Controls")
        control_layout = QVBoxLayout(control_group)

        self.lbl_base = QLabel("Base Scenario:")
        self.combo_base = QComboBox()
        self.combo_base.currentIndexChanged.connect(self.on_base_changed)
        control_layout.addWidget(self.lbl_base)
        control_layout.addWidget(self.combo_base)

        control_layout.addWidget(QLabel("Branch Option (Toggle):"))
        self.combo_option = QComboBox()
        control_layout.addWidget(self.combo_option)

        self.btn_branch = QPushButton("Branch Selected Node")
        self.btn_branch.clicked.connect(self.handle_branch)
        control_layout.addWidget(self.btn_branch)

        self.btn_delete = QPushButton("Delete Selected Node")
        self.btn_delete.clicked.connect(self.handle_delete)
        control_layout.addWidget(self.btn_delete)
        
        self.btn_save = QPushButton("Apply & Save All to Workspace")
        self.btn_save.setStyleSheet("background-color: #21ba45; color: white; font-weight: bold;")
        self.btn_save.clicked.connect(self.handle_apply)
        control_layout.addWidget(self.btn_save)

        control_layout.addStretch()
        left_panel.addWidget(control_group)
        
        main_layout.addLayout(left_panel, 1)

        # RIGHT PANEL
        self.scene = QGraphicsScene()
        self.view = QGraphicsView(self.scene)
        self.view.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.view.setDragMode(QGraphicsView.DragMode.RubberBandDrag)
        main_layout.addWidget(self.view, 4)

        self.node_items = {}
        self.edge_items = []

    def refresh_list(self):
        self.combo_base.blockSignals(True)
        self.combo_base.clear()
        
        # Scenarios minus frozen ones. We don't want to base a tree off a frozen node easily.
        # But for now let's just list all valid base scenarios from scenario controller
        scen_state = self.main_controller.scenarioController.get_state()
        valid_bases = []
        for name, data in scen_state.items():
            if not data.get("frozen", False):
                valid_bases.append(name)
        
        self.combo_base.addItems(valid_bases)

        # Restore selected base scenario
        tree_state = self.controller.get_state()
        base = tree_state.get("base_scenario")
        if base and base in valid_bases:
            self.combo_base.setCurrentText(base)

        self.combo_base.blockSignals(False)

        # Options
        self.combo_option.clear()
        self.combo_option.addItems(self.main_controller.get_options())

        self.draw_tree()
        self.update_ui_state()

    def on_base_changed(self):
        base = self.combo_base.currentText()
        if not base:
            return
        
        tree_state = self.controller.get_state()
        if tree_state.get("base_scenario") != base:
            if tree_state.get("nodes"):
                res = QMessageBox.question(self, "Change Base Scenario?", "Changing the base scenario will clear the current tree. Proceed?")
                if res != QMessageBox.StandardButton.Yes:
                    self.combo_base.blockSignals(True)
                    self.combo_base.setCurrentText(tree_state.get("base_scenario", ""))
                    self.combo_base.blockSignals(False)
                    return
            
            # Start fresh tree
            root_id = str(uuid.uuid4())
            new_state = {
                "base_scenario": base,
                "nodes": {
                    root_id: {
                        "parent_id": None,
                        "option_assignments": {},
                        "scenario_name": f"{base}_Root",
                        "is_invalid": False,
                        "pos_x": 0.0,
                        "pos_y": 0.0
                    }
                }
            }
            self.controller.set_state(new_state)
            self.draw_tree()

    def handle_branch(self):
        """Create a new child node by toggling the selected option on the parent."""
        selected = self.scene.selectedItems()
        if not selected or len(selected) != 1:
            return
        
        node_item = selected[0]
        if not hasattr(node_item, 'node_id'):
            return
        
        parent_id = node_item.node_id
        opt = self.combo_option.currentText()
        if not opt:
            return
        
        tree_state = self.controller.get_state()
        parent_node = tree_state["nodes"][parent_id]
        
        # New option assignment: copy parent, flip selected
        new_assignments = dict(parent_node.get("option_assignments", {}))
        parent_val = new_assignments.get(opt, False)
        new_assignments[opt] = not parent_val
        
        # Auto-generate name based on base and flipped option
        base_name = tree_state.get("base_scenario", "Base")
        flip_str = "ON" if new_assignments[opt] else "OFF"
        auto_name = parent_node.get("scenario_name", base_name) + f"_{opt}_{flip_str}"
        
        # Immediate prompt for scenario name
        final_name, ok = QInputDialog.getText(self, "New Branch Scenario Name", "Generated Scenario Name:", QLineEdit.EchoMode.Normal, auto_name)
        if not ok or not final_name.strip():
            return
        final_name = final_name.strip().replace(" ", "_")
        
        new_id = str(uuid.uuid4())
        
        # Position slightly offset from parent
        new_x = parent_node.get("pos_x", 0.0) + 150
        new_y = parent_node.get("pos_y", 0.0) + 100

        tree_state["nodes"][new_id] = {
            "parent_id": parent_id,
            "option_assignments": new_assignments,
            "scenario_name": final_name,
            "is_invalid": parent_node.get("is_invalid", False),
            "pos_x": new_x,
            "pos_y": new_y
        }
        
        self.controller.set_state(tree_state)
        # We need to save the sntr.json immediately upon structural edit (or rely on autosave)
        self.main_controller.save_project_payload()
        self.draw_tree()

    def handle_delete(self):
        """Delete selected nodes and all their descendants."""
        selected = self.scene.selectedItems()
        if not selected:
            return
        
        tree_state = self.controller.get_state()
        nodes = tree_state.get("nodes", {})
        
        ids_to_delete = set()
        for item in selected:
            if hasattr(item, 'node_id'):
                ids_to_delete.add(item.node_id)
        
        # cascade delete
        def collect_children(p_id):
            children = []
            for n_id, data in nodes.items():
                if data.get("parent_id") == p_id:
                    children.append(n_id)
                    children.extend(collect_children(n_id))
            return children
        
        all_to_delete = set(ids_to_delete)
        for d_id in ids_to_delete:
            all_to_delete.update(collect_children(d_id))
            
        for d_id in list(all_to_delete):
            if d_id in nodes:
                del nodes[d_id]
                
        self.controller.set_state(tree_state)
        self.main_controller.save_project_payload()
        self.draw_tree()
    
    def handle_apply(self):
        """Materialize tree nodes as frozen scenario configurations in the workspace."""
        tree_state = self.controller.get_state()
        nodes = tree_state.get("nodes", {})
        base_scen_name = tree_state.get("base_scenario")
        
        if not base_scen_name or not nodes:
            return
            
        scen_controller_state = self.main_controller.scenarioController.get_state()
        base_state = scen_controller_state.get(base_scen_name, {"common_options": {"n": 1}, "custom_options": {}})
        base_common = base_state.get("common_options", {"n": 1})
        base_custom = base_state.get("custom_options", {})
        
        # Check conflicts
        conflicts = []
        for n_id, data in nodes.items():
            if data.get("is_invalid", False):
                continue
            name = data.get("scenario_name")
            if name in scen_controller_state and not scen_controller_state[name].get("frozen", False):
                # Conflict: exists and is not a frozen scenario
                conflicts.append(name)
                
        if conflicts:
            conf_str = ", ".join(conflicts)
            res = QMessageBox.warning(self, "Conflicts Detected", 
                f"The following generated scenario names conflict with existing non-frozen scenarios:\n{conf_str}\n\nOverwrite them?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if res != QMessageBox.StandardButton.Yes:
                return

        # Materialize
        for n_id, data in nodes.items():
            if data.get("is_invalid", False):
                continue
            
            name = data.get("scenario_name")
            
            # Combine options
            new_custom = dict(base_custom)
            for opt, val in data.get("option_assignments", {}).items():
                new_custom[opt] = val
                
            scen_controller_state[name] = {
                "common_options": dict(base_common),
                "custom_options": new_custom,
                "frozen": True  # SNTR marker
            }
            
            if name not in self.main_controller.workspace_scenarios:
                self.main_controller.workspace_scenarios.append(name)
                
        self.main_controller.save_project_payload()
        QMessageBox.information(self, "Success", "Frozen scenarios successfully materialized to workspace.")
        
        # Refresh left side of suite config editor if it's there
        if hasattr(self.main_controller.app, 'tab_suite'):
            self.main_controller.app.tab_suite.refresh_list()

    def draw_tree(self):
        """Clear and redraw the scene graph from the current tree state."""
        # Save currently selected ids
        selected_ids = [item.node_id for item in self.scene.selectedItems() if hasattr(item, 'node_id')]

        self.scene.clear()
        self.node_items.clear()
        self.edge_items.clear()
        
        tree_state = self.controller.get_state()
        nodes = tree_state.get("nodes", {})
        
        if not nodes:
            self.update_ui_state()
            return
            
        # Draw Nodes
        for n_id, data in nodes.items():
            item = ScenarioNodeItem(n_id, data, self)
            item.setPos(data.get("pos_x", 0.0), data.get("pos_y", 0.0))
            self.scene.addItem(item)
            self.node_items[n_id] = item
            
            # Restore selection or auto-select root if it's the only node
            if n_id in selected_ids or len(nodes) == 1:
                item.setSelected(True)
            
        # Draw Edges
        for n_id, data in nodes.items():
            p_id = data.get("parent_id")
            if p_id and p_id in self.node_items:
                edge = ScenarioEdgeItem(self.node_items[p_id], self.node_items[n_id])
                self.scene.addItem(edge)
                self.edge_items.append(edge)
                
        self.update_ui_state()

    def update_edges(self):
        for e in self.edge_items:
            e.update_position()

    def on_selection_changed(self):
        self.update_ui_state()
    
    def update_ui_state(self):
        selected = self.scene.selectedItems()
        # Enable Branch only if 1 node selected and an option is available
        self.btn_branch.setEnabled(len(selected) == 1 and self.combo_option.count() > 0)
        self.btn_delete.setEnabled(len(selected) > 0)
        
class ScenarioNodeItem(QGraphicsRectItem):
    """Draggable rectangle representing a scenario node in the tree view."""
    def __init__(self, node_id, data, editor):
        super().__init__(-60, -30, 120, 60)
        self.node_id = node_id
        self.data = data
        self.editor = editor
        
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges)
        
        self.lbl = QGraphicsTextItem(data.get("scenario_name", "Untitled"), self)
        self.lbl.setPos(-55, -15)
        
        self.update_visuals()

    def update_visuals(self):
        if self.isSelected():
            pen = QPen(Qt.GlobalColor.blue, 3)
        else:
            pen = QPen(Qt.GlobalColor.black, 1)
        self.setPen(pen)
        
        if self.data.get("is_invalid", False):
            self.setBrush(QBrush(QColor(255, 200, 200))) # Red-ish for invalid
        else:
            self.setBrush(QBrush(QColor(240, 240, 240))) # Gray-ish for normal
            
    def itemChange(self, change, value):
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            tree_state = self.editor.controller.get_state()
            if self.node_id in tree_state.get("nodes", {}):
                tree_state["nodes"][self.node_id]["pos_x"] = self.pos().x()
                tree_state["nodes"][self.node_id]["pos_y"] = self.pos().y()
            self.editor.update_edges()
        elif change == QGraphicsItem.GraphicsItemChange.ItemSelectedHasChanged:
            self.update_visuals()
        return super().itemChange(change, value)

class ScenarioEdgeItem(QGraphicsLineItem):
    """Line connecting a parent node to a child node in the tree view."""
    def __init__(self, source_item, dest_item):
        super().__init__()
        self.source_item = source_item
        self.dest_item = dest_item
        self.setZValue(-1)
        self.setPen(QPen(Qt.GlobalColor.black, 2))
        self.update_position()

    def update_position(self):
        self.setLine(
            self.source_item.pos().x(), self.source_item.pos().y() + 30,
            self.dest_item.pos().x(), self.dest_item.pos().y() - 30
        )
