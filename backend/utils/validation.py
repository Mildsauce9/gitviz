"""
Validation utilities for enhanced parser output
Verifies that all 15 gaps have been properly fixed
"""

import json
import logging
from typing import Dict, List, Any, Tuple
from dataclasses import asdict

logger = logging.getLogger(__name__)


class ParserValidator:
    """Validates parser output completeness"""
    
    @staticmethod
    def validate_function_metadata(func_metadata: Dict) -> Tuple[bool, List[str]]:
        """
        Validate that function has all required enhanced metadata
        
        Checks for:
        - Gap #1: Full parameter details
        - Gap #5: Complexity metrics
        - Gap #10: Function type classification
        - Gap #14: Exception handling
        - Gap #15: I/O operations
        
        Returns:
            (is_valid, list of missing fields)
        """
        missing = []
        
        # Gap #1: Parameters with full details
        if 'params' in func_metadata:
            if not isinstance(func_metadata['params'], list):
                missing.append("params_not_list")
            elif func_metadata['params']:
                first_param = func_metadata['params'][0]
                if isinstance(first_param, dict):
                    required_param_fields = {'name', 'type_hint', 'kind'}
                    if not required_param_fields.issubset(first_param.keys()):
                        missing.append("params_missing_details")
                else:
                    missing.append("params_not_enhanced")
        
        # Gap #5: Complexity metrics
        if 'complexity' not in func_metadata:
            missing.append("missing_complexity_metrics")
        else:
            complexity = func_metadata['complexity']
            if not isinstance(complexity, dict):
                missing.append("complexity_not_dict")
            else:
                required_complexity_fields = {'cyclomatic_complexity', 'lines_of_code', 'branch_count'}
                if not required_complexity_fields.issubset(complexity.keys()):
                    missing.append("complexity_incomplete")
        
        # Gap #10: Function type classification
        if 'function_type' not in func_metadata:
            missing.append("missing_function_type")
        elif func_metadata['function_type'] not in ['regular', 'async', 'generator', 'lambda', 'coroutine']:
            missing.append("invalid_function_type")
        
        # Gap #14: Exception handling
        if 'exceptions' not in func_metadata:
            missing.append("missing_exceptions_field")
        elif not isinstance(func_metadata['exceptions'], list):
            missing.append("exceptions_not_list")
        
        # Gap #15: I/O operations
        if 'io_operations' not in func_metadata:
            missing.append("missing_io_operations")
        elif not isinstance(func_metadata['io_operations'], list):
            missing.append("io_operations_not_list")
        
        # Gap #3: Call context
        if 'calls' in func_metadata and func_metadata['calls']:
            first_call = func_metadata['calls'][0]
            if isinstance(first_call, dict):
                required_call_fields = {'name', 'type', 'line'}
                if not required_call_fields.issubset(first_call.keys()):
                    missing.append("calls_missing_context")
        
        return len(missing) == 0, missing
    
    @staticmethod
    def validate_class_metadata(class_metadata: Dict) -> Tuple[bool, List[str]]:
        """
        Validate that class has all required enhanced metadata
        
        Checks for:
        - Gap #2: Base classes and inheritance
        - Gap #2: Method metadata
        - Gap #2: Attribute metadata
        
        Returns:
            (is_valid, list of missing fields)
        """
        missing = []
        
        # Gap #2: Base classes
        if 'base_classes' not in class_metadata:
            missing.append("missing_base_classes")
        
        # Gap #2: Is abstract flag
        if 'is_abstract' not in class_metadata:
            missing.append("missing_is_abstract")
        
        # Gap #2: Methods with full metadata
        if 'methods' not in class_metadata:
            missing.append("missing_methods")
        elif class_metadata['methods']:
            first_method = class_metadata['methods'][0]
            if isinstance(first_method, dict):
                required_method_fields = {'name', 'visibility', 'params'}
                if not required_method_fields.issubset(first_method.keys()):
                    missing.append("methods_missing_details")
        
        # Gap #2: Attributes with types
        if 'attributes' not in class_metadata:
            missing.append("missing_attributes")
        elif class_metadata['attributes']:
            first_attr = class_metadata['attributes'][0]
            if isinstance(first_attr, dict):
                required_attr_fields = {'name', 'type_hint'}
                if not required_attr_fields.issubset(first_attr.keys()):
                    missing.append("attributes_missing_types")
        
        return len(missing) == 0, missing
    
    @staticmethod
    def validate_call_graph(call_graph: Dict) -> Tuple[bool, List[str]]:
        """
        Validate that call graph has enhanced context
        
        Checks for:
        - Gap #3: Call context (line, params, type)
        - Gap #6: Cycle detection
        
        Returns:
            (is_valid, list of missing fields)
        """
        missing = []
        
        if not call_graph:
            return True, []
        
        # Check first node
        first_func_name = list(call_graph.keys())[0]
        first_node = call_graph[first_func_name]
        
        # Gap #3: Calls with context
        if 'calls' in first_node and first_node['calls']:
            first_call = first_node['calls'][0]
            if isinstance(first_call, dict):
                required_call_fields = {'name', 'type', 'line'}
                if not required_call_fields.issubset(first_call.keys()):
                    missing.append("call_graph_calls_missing_context")
        
        # Gap #3: Called_by with context
        if 'called_by' in first_node and first_node['called_by']:
            first_caller = first_node['called_by'][0]
            if isinstance(first_caller, dict):
                required_caller_fields = {'name', 'file', 'line'}
                if not required_caller_fields.issubset(first_caller.keys()):
                    missing.append("call_graph_called_by_missing_context")
        
        # Gap #6: Cycle detection
        if 'cycles' not in first_node:
            missing.append("call_graph_missing_cycles")
        elif not isinstance(first_node['cycles'], list):
            missing.append("cycles_not_list")
        
        return len(missing) == 0, missing
    
    @staticmethod
    def validate_imports(imports: List[Dict]) -> Tuple[bool, List[str]]:
        """
        Validate that imports have usage tracking
        
        Checks for:
        - Gap #4: Import type classification
        - Gap #4: Usage tracking
        
        Returns:
            (is_valid, list of missing fields)
        """
        missing = []
        
        if not imports:
            return True, []
        
        first_import = imports[0]
        
        # Gap #4: Import type
        if 'import_type' not in first_import:
            missing.append("missing_import_type")
        elif first_import['import_type'] not in ['regular', 'from', 'relative']:
            missing.append("invalid_import_type")
        
        # Gap #4: Usage tracking
        if 'used_by' not in first_import:
            missing.append("missing_used_by")
        elif not isinstance(first_import['used_by'], list):
            missing.append("used_by_not_list")
        
        return len(missing) == 0, missing
    
    @staticmethod
    def validate_execution_flow(flow: Dict) -> Tuple[bool, List[str]]:
        """
        Validate that execution flow has enhanced context
        
        Checks for:
        - Gap #6: Branch detection
        - Gap #7: Execution step context
        
        Returns:
            (is_valid, list of missing fields)
        """
        missing = []
        
        # Gap #6: Branch detection
        if 'branches' not in flow:
            missing.append("flow_missing_branches")
        
        if 'loops_detected' not in flow:
            missing.append("flow_missing_loops_detected")
        
        if 'recursion_detected' not in flow:
            missing.append("flow_missing_recursion_detected")
        
        # Gap #7: Execution step context
        if 'execution_path' in flow and flow['execution_path']:
            first_step = flow['execution_path'][0]
            if isinstance(first_step, dict):
                required_step_fields = {'step', 'function', 'depth', 'file'}
                if not required_step_fields.issubset(first_step.keys()):
                    missing.append("execution_step_missing_context")
        
        return len(missing) == 0, missing
    
    @staticmethod
    def validate_complete_analysis(analysis: Dict) -> Dict[str, Any]:
        """
        Validate entire analysis output for all gap fixes
        
        Returns:
            {
                'valid': bool,
                'coverage': {
                    'gap_1_parameters': bool,
                    'gap_2_classes': bool,
                    'gap_3_call_graph': bool,
                    'gap_4_imports': bool,
                    'gap_5_complexity': bool,
                    'gap_6_control_flow': bool,
                    'gap_7_execution_flow': bool,
                    'gap_8_data_flow': bool,
                    'gap_9_module_structure': bool,
                    'gap_10_function_types': bool,
                    'gap_11_lifecycle': bool,
                    'gap_12_test_coverage': bool,
                    'gap_13_performance': bool,
                    'gap_14_exceptions': bool,
                    'gap_15_io_tracking': bool
                },
                'issues': List[str]
            }
        """
        result = {
            'valid': True,
            'coverage': {},
            'issues': []
        }
        
        try:
            files = analysis.get('files', [])
            call_graph = analysis.get('call_graph', {})
            execution_flows = analysis.get('execution_flows', [])
            
            if not files:
                result['issues'].append("No files analyzed")
                result['valid'] = False
                return result
            
            first_file = files[0]
            
            # Gap #1: Function parameters
            if first_file.get('functions'):
                func_valid, func_issues = ParserValidator.validate_function_metadata(
                    first_file['functions'][0]
                )
                result['coverage']['gap_1_parameters'] = func_valid
                result['issues'].extend([f"Gap #1: {i}" for i in func_issues])
            
            # Gap #2: Class metadata
            if first_file.get('classes'):
                class_valid, class_issues = ParserValidator.validate_class_metadata(
                    first_file['classes'][0]
                )
                result['coverage']['gap_2_classes'] = class_valid
                result['issues'].extend([f"Gap #2: {i}" for i in class_issues])
            
            # Gap #3, #6: Call graph and cycles
            call_valid, call_issues = ParserValidator.validate_call_graph(call_graph)
            result['coverage']['gap_3_call_graph'] = call_valid
            result['coverage']['gap_6_control_flow'] = 'cycles' in call_issues
            result['issues'].extend([f"Gap #3/#6: {i}" for i in call_issues])
            
            # Gap #4: Imports
            if first_file.get('dependencies'):
                import_valid, import_issues = ParserValidator.validate_imports(
                    first_file['dependencies']
                )
                result['coverage']['gap_4_imports'] = import_valid
                result['issues'].extend([f"Gap #4: {i}" for i in import_issues])
            
            # Gap #5: Complexity metrics
            has_complexity = (
                first_file.get('functions') and 
                first_file['functions'][0].get('complexity')
            )
            result['coverage']['gap_5_complexity'] = has_complexity
            if not has_complexity:
                result['issues'].append("Gap #5: Missing complexity metrics")
            
            # Gap #7: Execution flows
            if execution_flows:
                flow_valid, flow_issues = ParserValidator.validate_execution_flow(
                    execution_flows[0]
                )
                result['coverage']['gap_7_execution_flow'] = flow_valid
                result['issues'].extend([f"Gap #7: {i}" for i in flow_issues])
            
            # Gap #8: Data flows
            has_data_flows = first_file.get('data_flows') is not None
            result['coverage']['gap_8_data_flow'] = has_data_flows
            if not has_data_flows:
                result['issues'].append("Gap #8: Missing data flow tracking")
            
            # Gap #9: Module structure
            has_module_structure = first_file.get('module_structure') is not None
            result['coverage']['gap_9_module_structure'] = has_module_structure
            if not has_module_structure:
                result['issues'].append("Gap #9: Missing module structure")
            
            # Gap #10: Function types
            has_func_types = (
                first_file.get('functions') and
                first_file['functions'][0].get('function_type')
            )
            result['coverage']['gap_10_function_types'] = has_func_types
            if not has_func_types:
                result['issues'].append("Gap #10: Missing function type classification")
            
            # Gap #11: Decorators/Lifecycle
            has_decorators = (
                first_file.get('functions') and
                first_file['functions'][0].get('decorators') is not None
            )
            result['coverage']['gap_11_lifecycle'] = has_decorators
            if not has_decorators:
                result['issues'].append("Gap #11: Missing decorator/lifecycle tracking")
            
            # Gap #12: Test coverage
            has_test_coverage = (
                first_file.get('functions') and
                first_file['functions'][0].get('test_coverage') is not None
            )
            result['coverage']['gap_12_test_coverage'] = has_test_coverage
            
            # Gap #13: Performance (complexity is performance indicator)
            result['coverage']['gap_13_performance'] = has_complexity
            
            # Gap #14: Exception handling
            has_exceptions = (
                first_file.get('functions') and
                first_file['functions'][0].get('exceptions') is not None
            )
            result['coverage']['gap_14_exceptions'] = has_exceptions
            if not has_exceptions:
                result['issues'].append("Gap #14: Missing exception handling tracking")
            
            # Gap #15: I/O operations
            has_io_ops = (
                first_file.get('functions') and
                first_file['functions'][0].get('io_operations') is not None
            )
            result['coverage']['gap_15_io_tracking'] = has_io_ops
            if not has_io_ops:
                result['issues'].append("Gap #15: Missing I/O operation tracking")
            
            # Overall validity
            result['valid'] = all(result['coverage'].values())
            
        except Exception as e:
            logger.error(f"Validation error: {e}")
            result['valid'] = False
            result['issues'].append(f"Validation exception: {str(e)}")
        
        return result


def print_validation_report(analysis: Dict):
    """Print a nice validation report"""
    validator = ParserValidator()
    validation = validator.validate_complete_analysis(analysis)
    
    print("\n" + "="*60)
    print("PARSER ENHANCEMENT VALIDATION REPORT")
    print("="*60)
    
    coverage = validation['coverage']
    print(f"\nOverall Status: {'✅ VALID' if validation['valid'] else '❌ INVALID'}")
    print(f"Gap Coverage: {sum(1 for v in coverage.values() if v)}/{len(coverage)}")
    
    print("\nGap Fixes:")
    for gap_num in range(1, 16):
        key = f'gap_{gap_num}_{"parameters" if gap_num == 1 else "classes" if gap_num == 2 else "call_graph" if gap_num == 3 else "imports" if gap_num == 4 else "complexity" if gap_num == 5 else "control_flow" if gap_num == 6 else "execution_flow" if gap_num == 7 else "data_flow" if gap_num == 8 else "module_structure" if gap_num == 9 else "function_types" if gap_num == 10 else "lifecycle" if gap_num == 11 else "test_coverage" if gap_num == 12 else "performance" if gap_num == 13 else "exceptions" if gap_num == 14 else "io_tracking"}'
        status = coverage.get(key, False)
        print(f"  Gap #{gap_num:2d}: {'✅' if status else '❌'}")
    
    if validation['issues']:
        print("\nIssues Found:")
        for issue in validation['issues']:
            print(f"  - {issue}")
    
    print("\n" + "="*60 + "\n")
    
    return validation
