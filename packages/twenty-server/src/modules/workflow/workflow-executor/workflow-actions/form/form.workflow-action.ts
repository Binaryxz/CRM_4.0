import { Injectable } from '@nestjs/common';

import { resolveInput } from 'twenty-shared/utils';

import { type WorkflowAction } from 'src/modules/workflow/workflow-executor/interfaces/workflow-action.interface';

import {
  WorkflowStepExecutorException,
  WorkflowStepExecutorExceptionCode,
} from 'src/modules/workflow/workflow-executor/exceptions/workflow-step-executor.exception';
import { type WorkflowActionInput } from 'src/modules/workflow/workflow-executor/types/workflow-action-input';
import { type WorkflowActionOutput } from 'src/modules/workflow/workflow-executor/types/workflow-action-output.type';
import { findStepOrThrow } from 'src/modules/workflow/workflow-executor/utils/find-step-or-throw.util';
import { isWorkflowFormAction } from 'src/modules/workflow/workflow-executor/workflow-actions/form/guards/is-workflow-form-action.guard';
import { WorkflowRunWorkspaceService } from 'src/modules/workflow/workflow-runner/workflow-run/workflow-run.workspace-service';

@Injectable()
export class FormWorkflowAction implements WorkflowAction {
  constructor(
    private readonly workflowRunWorkspaceService: WorkflowRunWorkspaceService,
  ) {}

  async execute({
    currentStepId,
    steps,
    context,
    runInfo,
  }: WorkflowActionInput): Promise<WorkflowActionOutput> {
    const step = findStepOrThrow({
      stepId: currentStepId,
      steps,
    });

    if (!isWorkflowFormAction(step)) {
      throw new WorkflowStepExecutorException(
        'Step is not a form action',
        WorkflowStepExecutorExceptionCode.INVALID_STEP_TYPE,
      );
    }

    // Vendas Soberana: default values may reference earlier steps (e.g. a form that shows the message an
    // HTTP step returned). Resolve them once, when the form is reached, so the person filling it sees text.
    const fields = step.settings.input ?? [];
    const hasVariables = fields.some(
      (field) =>
        typeof field.value === 'string' && field.value.includes('{{'),
    );

    if (hasVariables) {
      const resolvedFields = fields.map((field) =>
        typeof field.value === 'string' && field.value.includes('{{')
          ? { ...field, value: resolveInput(field.value, context) }
          : field,
      );

      await this.workflowRunWorkspaceService.updateWorkflowRunStep({
        workflowRunId: runInfo.workflowRunId,
        workspaceId: runInfo.workspaceId,
        step: {
          ...step,
          settings: { ...step.settings, input: resolvedFields },
        },
      });
    }

    return {
      pendingEvent: true,
    };
  }
}
